"""Lõi nhận dạng giọng nói (Whisper qua faster-whisper), không phụ thuộc giao diện."""
import ctypes
import importlib.util
import logging
import os
import re
import shutil
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import exporter, formatter
from .config import BEST_MODEL, DEFAULT_MODEL, LANGUAGES, MODELS, bundled_models_dir, data_dir
from .formatter import Segment
from .media import is_video

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

log = logging.getLogger("aitranscribe")


def _preload_cpp_runtime():
    """Windows chưa cài Visual C++ Redistributable: dùng bản msvcp140 đi kèm PySide6.

    Không có bước này, ctranslate2 và onnxruntime không nạp được DLL.
    """
    if sys.platform != "win32":
        return
    spec = importlib.util.find_spec("PySide6")
    if not spec or not spec.submodule_search_locations:
        return
    folder = Path(spec.submodule_search_locations[0])
    for name in ("msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_codecvt_ids.dll"):
        if not (folder / name).is_file():
            continue
        try:
            ctypes.WinDLL(str(folder / name))
        except OSError:
            log.warning("Không nạp được %s", name)


_preload_cpp_runtime()

SAMPLE_RATE = 16000
STEP_LOAD, STEP_VOICE, STEP_AI, STEP_TEXT = range(4)


# thời gian xử lý ước tính cho mỗi giây âm thanh trên CPU phổ thông (chỉ để vẽ tiến trình)
SPEED = {"tiny": 0.1, "base": 0.15, "small": 0.35, "medium": 1.0, "large-v3-turbo": 0.55, "large-v3": 2.2}
WINDOW = 30.0                      # Whisper đọc âm thanh theo từng cửa sổ 30 giây
AI_FROM, AI_TO = 0.15, 0.95        # phần thanh tiến trình dành cho bước nhận dạng


# Câu mẫu có đủ dấu câu, nhắc mô hình ở mọi cửa sổ âm thanh để không viết liền một mạch
PUNCTUATION_HINT = {
    "vi": "Xin chào quý vị, hôm nay chúng ta cùng bắt đầu. Các bạn đã sẵn sàng chưa? Vâng, mời các bạn lắng nghe.",
}


def build_hotwords(code, user_words: str, auto_format: bool):
    """Gợi ý đưa vào mô hình: câu mẫu dấu câu (nếu có cho ngôn ngữ này) và tên riêng người dùng nhập."""
    names = ", ".join(w.strip() for w in re.split(r"[,\n]", user_words) if w.strip())
    parts = [PUNCTUATION_HINT.get(code, "") if auto_format else "", names]
    return " ".join(p for p in parts if p) or None


class Cancelled(Exception):
    pass


class TranscribeError(Exception):
    """Lỗi có thông điệp tiếng Việt dành cho người dùng."""


@dataclass
class Options:
    model: str = "small"
    language: str = "auto"
    fmt: str = "txt"
    output_dir: str = ""          # rỗng = cùng thư mục với tệp gốc
    auto_format: bool = True
    normalize: bool = False
    hotwords: str = ""            # tên riêng, thuật ngữ cách nhau bằng dấu phẩy
    replacements: str = ""        # mỗi dòng "từ sai = từ đúng"
    heading: str = exporter.DEFAULT_HEADING   # tiêu đề tệp Word, rỗng = không ghi
    show_source: bool = False     # ghi tên tệp nguồn và thời lượng dưới tiêu đề


@dataclass
class Result:
    source: Path
    output: Path
    fmt: str
    text: str                     # văn bản đã định dạng
    content: str                  # đúng nội dung đã ghi (SRT hoặc văn bản)
    language: str = ""
    duration: float = 0.0
    cues: list = field(default_factory=list)
    words: list = field(default_factory=list)   # [(bắt đầu, kết thúc, từ, độ tin cậy)]
    elapsed: float = 0.0
    heading: str = exporter.DEFAULT_HEADING
    show_source: bool = False


def total_ram_gb() -> float:
    try:
        if sys.platform == "win32":
            class MemoryStatus(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [
                    (n, ctypes.c_ulonglong) for n in (
                        "ullTotalPhys", "ullAvailPhys", "ullTotalPageFile", "ullAvailPageFile",
                        "ullTotalVirtual", "ullAvailVirtual", "ullAvailExtendedVirtual")]

            status = MemoryStatus()
            status.dwLength = ctypes.sizeof(status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return status.ullTotalPhys / 1024 ** 3
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024 ** 3
    except (OSError, ValueError, AttributeError):
        return 0.0


def model_info(name: str):
    return next(m for m in MODELS if m[0] == name)


def ram_warning(name: str) -> str:
    _, label, need, _, _ = model_info(name)
    have = total_ram_gb()
    # RAM báo về luôn nhỏ hơn dung lượng danh định một chút
    if have and have < need * 0.9:
        return (f"Mô hình {label} cần khoảng {need} GB RAM, máy này có {have:.1f} GB. "
                "Phần mềm có thể chạy rất chậm hoặc bị đóng đột ngột.")
    return ""


def _is_complete(p: Path) -> bool:
    return (p / ".complete").exists() and (p / "model.bin").exists()


def model_path(name: str) -> Path:
    """Ưu tiên mô hình đi kèm bộ cài; nếu không có thì dùng thư mục dữ liệu người dùng."""
    bundled = bundled_models_dir() / name
    return bundled if _is_complete(bundled) else data_dir() / "models" / name


def model_ready(name: str) -> bool:
    return _is_complete(model_path(name))


def default_model() -> str:
    return BEST_MODEL if model_ready(BEST_MODEL) else DEFAULT_MODEL


def _folder_size(p: Path) -> int:
    total = 0
    for f in p.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:
            pass
    return total


def download_model(name: str, on_progress=None):
    """Tải mô hình một lần duy nhất; các lần sau chạy hoàn toàn ngoại tuyến."""
    from faster_whisper.utils import download_model as fetch

    target = model_path(name)
    target.mkdir(parents=True, exist_ok=True)
    _, label, _, size_mb, _ = model_info(name)
    free = shutil.disk_usage(target).free / 1024 ** 2
    if free < size_mb * 1.2:
        raise TranscribeError(f"Ổ đĩa không đủ chỗ để tải mô hình {label} (cần khoảng {size_mb} MB).")
    done = threading.Event()

    def watch():
        while not done.wait(0.7):
            if on_progress:
                on_progress(min(0.99, _folder_size(target) / (size_mb * 1024 ** 2)))

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()
    try:
        fetch(name, output_dir=str(target))
    except Exception as exc:
        log.exception("Tải mô hình %s thất bại", name)
        raise TranscribeError(
            f"Không tải được mô hình {label}. Lần đầu sử dụng cần kết nối Internet.") from exc
    finally:
        done.set()
        watcher.join()
    (target / ".complete").write_text("ok", encoding="ascii")


class Transcriber:
    def __init__(self):
        self._model = None
        self._name = None
        self.speed = dict(SPEED)

    def ensure_model(self, name: str, on_status=None):
        if self._name == name and self._model is not None:
            return
        label = model_info(name)[1]
        status = on_status or (lambda _msg: None)
        if not model_ready(name):
            status(f"Đang tải mô hình {label} (chỉ lần đầu)...")
            download_model(name, lambda f: status(f"Đang tải mô hình {label} (chỉ lần đầu)... {f:.0%}"))
        status(f"Đang nạp mô hình {label}...")
        import ctranslate2
        from faster_whisper import WhisperModel

        self._model = None
        gpu = ctranslate2.get_cuda_device_count() > 0
        path = str(model_path(name))
        try:
            if gpu:
                try:
                    self._model = WhisperModel(path, device="cuda", compute_type="int8_float16")
                except Exception:
                    log.exception("Không dùng được GPU, chuyển sang CPU")
            if self._model is None:
                self._model = WhisperModel(path, device="cpu", compute_type="int8",
                                           cpu_threads=os.cpu_count() or 4)
        except Exception as exc:
            log.exception("Nạp mô hình thất bại")
            try:  # đánh dấu hỏng để lần sau tải lại
                (model_path(name) / ".complete").unlink(missing_ok=True)
            except OSError:
                log.warning("Không có quyền sửa thư mục mô hình %s", model_path(name))
            raise TranscribeError(f"Không nạp được mô hình {label}. Hãy thử chạy lại để tải lại mô hình.") from exc
        self._name = name
        status("")

    def run(self, source, opts: Options, on_step=None, on_progress=None, cancel=None, on_status=None) -> Result:
        """Xử lý một tệp. on_step(bước, chi_tiết); cancel: threading.Event.

        on_progress(đã_đạt, mốc_kế_tiếp, số_giây_dự_kiến, giây_còn_lại): giao diện dùng mốc kế tiếp
        để thanh tiến trình chạy mượt giữa hai lần mô hình trả kết quả. giây_còn_lại < 0 là chưa biết.
        """
        source = Path(source)
        step = on_step or (lambda _i, _d="": None)
        report = on_progress or (lambda *_a: None)
        started = time.monotonic()

        def progress(value, ceiling=None, seconds=0.0, eta=-1.0):
            report(value, value if ceiling is None else ceiling, seconds, eta)

        def check():
            if cancel is not None and cancel.is_set():
                raise Cancelled()

        check()
        step(STEP_LOAD, "")
        if not source.is_file():
            raise TranscribeError("Không tìm thấy tệp. Tệp có thể đã bị di chuyển hoặc xóa.")
        progress(0.0, 0.05, 3.0)
        from faster_whisper.audio import decode_audio

        try:
            audio = decode_audio(str(source), sampling_rate=SAMPLE_RATE)
        except Exception as exc:
            log.exception("Không giải mã được %s", source)
            reason = "Video không có luồng âm thanh hoặc tệp bị hỏng." if is_video(source) \
                else "Tệp âm thanh bị hỏng hoặc định dạng không đọc được."
            raise TranscribeError(reason) from exc
        duration = len(audio) / SAMPLE_RATE
        if duration < 0.1:
            raise TranscribeError("Tệp không chứa dữ liệu âm thanh.")
        progress(0.05, 0.1, 1.0 + duration / 120)
        check()

        step(STEP_VOICE, "")
        from faster_whisper.vad import VadOptions, get_speech_timestamps

        if not get_speech_timestamps(audio, VadOptions(min_silence_duration_ms=500)):
            raise TranscribeError("Không phát hiện giọng nói trong tệp.")
        progress(0.1, AI_FROM, 8.0)
        check()

        step(STEP_AI, "")
        self.ensure_model(opts.model, on_status)
        check()
        _, _, code, prompt = next(l for l in LANGUAGES if l[0] == opts.language)
        if code is None:
            detected, probability, _ = self._model.detect_language(audio, vad_filter=True)
            if probability >= 0.6:
                code = detected
        check()
        segments_iter, info = self._model.transcribe(
            audio,
            language=code,
            initial_prompt=prompt,
            beam_size=5,
            hotwords=build_hotwords(code, opts.hotwords, opts.auto_format),
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
            condition_on_previous_text=False,
            word_timestamps=True,
        )
        language = info.language
        segments, words = [], []
        speed = self.speed.get(opts.model, 1.0)
        ai_started = time.monotonic()

        def advance(position):
            fraction = min(1.0, position / duration)
            span = AI_TO - AI_FROM
            ahead = min(1.0, (position + WINDOW) / duration)
            seconds = max(1.0, (ahead - fraction) * duration * speed + 2.0)
            progress(AI_FROM + span * fraction, AI_FROM + span * ahead, seconds,
                     (duration - position) * speed + 1.0)
            step(STEP_AI, f"{fraction:.0%}")

        advance(0.0)
        for seg in segments_iter:
            check()
            segments.append(Segment(seg.start, seg.end, seg.text))
            for w in seg.words or []:
                words.append((w.start, w.end, w.word, w.probability))
            done = min(duration, seg.end)
            if done > 5:  # học tốc độ thật của máy để ước tính chính xác dần
                speed = (time.monotonic() - ai_started) / done
            advance(done)
        if not any(s.text.strip() for s in segments):
            raise TranscribeError("Không nhận dạng được nội dung nào từ tệp.")
        self.speed[opts.model] = max(0.02, (time.monotonic() - ai_started) / duration)

        check()
        step(STEP_TEXT, "")
        progress(AI_TO, 0.99, 2.0, 1.0)
        if opts.auto_format:
            text = formatter.blocks_to_text(formatter.build_blocks(segments, language, opts.normalize))
        else:
            text = formatter.raw_text(segments)
        cues = exporter.split_cues(segments, [w[:3] for w in words] or None)
        if opts.auto_format:
            for cue in cues:
                cue.text = formatter.fix_common(cue.text, language)
        rules = formatter.parse_replacements(opts.replacements)
        if rules:
            text = formatter.apply_replacements(text, rules)
            for cue in cues:
                cue.text = formatter.apply_replacements(cue.text, rules)
        content = exporter.to_srt(cues) if opts.fmt == "srt" else text

        folder = Path(opts.output_dir) if opts.output_dir else source.parent
        try:
            folder.mkdir(parents=True, exist_ok=True)
            output = exporter.unique_path(folder, source.stem, opts.fmt)
            exporter.write_output(output, opts.fmt, content, source.name, duration, opts.heading, opts.show_source)
        except OSError as exc:
            log.exception("Không ghi được kết quả")
            raise TranscribeError(f"Không ghi được tệp kết quả vào thư mục: {folder}") from exc
        progress(1.0, eta=0.0)
        return Result(source, output, opts.fmt, text, content, language, duration, cues, words,
                      time.monotonic() - started, opts.heading, opts.show_source)
