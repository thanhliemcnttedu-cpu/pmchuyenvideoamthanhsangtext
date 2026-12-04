"""Thu âm trực tiếp từ micro bằng WinMM (có sẵn trong Windows, không cần thư viện ngoài).

Âm thanh được ghi thẳng ra tệp WAV 16 kHz mono trong lúc thu, nên thu dài không tốn RAM
và tệp vẫn mở được nếu phần mềm bị đóng đột ngột.
"""
import array
import ctypes
import logging
import math
import shutil
import sys
import threading
import time
import wave
from ctypes import wintypes
from pathlib import Path

log = logging.getLogger("aitranscribe")

RATE = 16000
CHUNK_BYTES = RATE // 10 * 2      # 100 ms
BUFFERS = 30                      # đệm 3 giây phòng khi máy bận
MIN_FREE_BYTES = 200 * 1024 ** 2
DEFAULT_DEVICE = -1               # WAVE_MAPPER: micro mặc định của Windows


class RecordError(Exception):
    """Lỗi có thông điệp tiếng Việt dành cho người dùng."""


def level_of(data: bytes) -> float:
    """Mức âm lượng 0..1 theo thang decibel (-60 dB trở xuống coi là im lặng)."""
    samples = array.array("h", data[:len(data) // 2 * 2])
    if not samples:
        return 0.0
    rms = math.sqrt(sum(s * s for s in samples) / len(samples)) / 32768
    if rms <= 0:
        return 0.0
    return max(0.0, min(1.0, (20 * math.log10(rms) + 60) / 54))


class _WaveFormat(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD),
                ("nSamplesPerSec", wintypes.DWORD), ("nAvgBytesPerSec", wintypes.DWORD),
                ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD), ("cbSize", wintypes.WORD)]


class _WaveHeader(ctypes.Structure):
    _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD),
                ("dwBytesRecorded", wintypes.DWORD), ("dwUser", ctypes.c_size_t),
                ("dwFlags", wintypes.DWORD), ("dwLoops", wintypes.DWORD),
                ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]


class _WaveInCaps(ctypes.Structure):
    _fields_ = [("wMid", wintypes.WORD), ("wPid", wintypes.WORD), ("vDriverVersion", wintypes.UINT),
                ("szPname", wintypes.WCHAR * 32), ("dwFormats", wintypes.DWORD),
                ("wChannels", wintypes.WORD), ("wReserved1", wintypes.WORD)]


def _winmm():
    if sys.platform != "win32":
        raise RecordError("Thu âm trực tiếp hiện chỉ hỗ trợ trên Windows.")
    dll = ctypes.WinDLL("winmm")
    handle, header = ctypes.c_void_p, ctypes.POINTER(_WaveHeader)
    dll.waveInOpen.argtypes = [ctypes.POINTER(handle), wintypes.UINT, ctypes.POINTER(_WaveFormat),
                               ctypes.c_size_t, ctypes.c_size_t, wintypes.DWORD]
    for name in ("waveInPrepareHeader", "waveInUnprepareHeader", "waveInAddBuffer"):
        getattr(dll, name).argtypes = [handle, header, wintypes.UINT]
    for name in ("waveInStart", "waveInStop", "waveInReset", "waveInClose"):
        getattr(dll, name).argtypes = [handle]
    dll.waveInGetDevCapsW.argtypes = [ctypes.c_size_t, ctypes.POINTER(_WaveInCaps), wintypes.UINT]
    return dll


def list_devices() -> list:
    """[(chỉ số, tên)] của các micro đang cắm. Rỗng nếu máy không có micro."""
    try:
        dll = _winmm()
    except (RecordError, OSError):
        return []
    result = []
    for i in range(dll.waveInGetNumDevs()):
        caps = _WaveInCaps()
        if dll.waveInGetDevCapsW(i, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
            result.append((i, caps.szPname))
    return result


class WinMicrophone:
    """Nguồn âm thanh: open() > read() lặp lại > close()."""

    def __init__(self, device: int = DEFAULT_DEVICE):
        self.device = device
        self._handle = None

    def open(self):
        dll = self._dll = _winmm()
        if not dll.waveInGetNumDevs():
            raise RecordError("Không tìm thấy micro. Hãy cắm micro hoặc bật thiết bị thu âm trong Windows.")
        fmt = _WaveFormat(1, 1, RATE, RATE * 2, 2, 16, 0)
        handle = ctypes.c_void_p()
        device = 0xFFFFFFFF if self.device < 0 else self.device
        if dll.waveInOpen(ctypes.byref(handle), device, ctypes.byref(fmt), 0, 0, 0):
            raise RecordError("Không mở được micro. Hãy kiểm tra Cài đặt Windows > Quyền riêng tư > Micrô, "
                              "và đóng phần mềm khác đang dùng micro.")
        self._handle = handle
        self._buffers, self._headers, self._next = [], [], 0
        try:
            for _ in range(BUFFERS):
                data = ctypes.create_string_buffer(CHUNK_BYTES)
                head = _WaveHeader(ctypes.addressof(data), CHUNK_BYTES)
                self._buffers.append(data)
                self._headers.append(head)
                self._call(dll.waveInPrepareHeader(handle, ctypes.byref(head), ctypes.sizeof(head)))
                self._call(dll.waveInAddBuffer(handle, ctypes.byref(head), ctypes.sizeof(head)))
            self._call(dll.waveInStart(handle))
        except RecordError:
            self.close()
            raise

    @staticmethod
    def _call(code):
        if code:
            raise RecordError(f"Micro báo lỗi (mã {code}).")

    def read(self, requeue: bool = True) -> bytes:
        """Trả về các khối đã thu xong, đúng thứ tự; rỗng nếu chưa có."""
        out = []
        for _ in range(BUFFERS):
            head = self._headers[self._next]
            if not head.dwFlags & 1:      # WHDR_DONE
                break
            out.append(ctypes.string_at(head.lpData, head.dwBytesRecorded))
            if requeue:
                head.dwFlags &= ~1
                head.dwBytesRecorded = 0
                self._call(self._dll.waveInAddBuffer(self._handle, ctypes.byref(head), ctypes.sizeof(head)))
            else:
                head.dwFlags &= ~1
            self._next = (self._next + 1) % BUFFERS
        return b"".join(out)

    def drain(self) -> bytes:
        """Dừng thu và lấy phần âm thanh còn nằm trong bộ đệm."""
        self._dll.waveInReset(self._handle)
        return self.read(requeue=False)

    def close(self):
        if self._handle is None:
            return
        self._dll.waveInReset(self._handle)
        for head in self._headers:
            self._dll.waveInUnprepareHeader(self._handle, ctypes.byref(head), ctypes.sizeof(head))
        self._dll.waveInClose(self._handle)
        self._handle = None


class Recorder:
    """Thu từ một nguồn âm thanh vào tệp WAV trên luồng nền."""

    def __init__(self, path, source=None):
        self.path = Path(path)
        self.source = source or WinMicrophone()
        self.level = 0.0
        self.peak = 0.0
        self.error = ""
        self.paused = False
        self._bytes = 0
        self._stop = threading.Event()
        self._thread = None

    @property
    def seconds(self) -> float:
        return self._bytes / (RATE * 2)

    @property
    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.path.parent).free < MIN_FREE_BYTES:
            raise RecordError("Ổ đĩa gần đầy, không đủ chỗ để thu âm.")
        self.source.open()
        try:
            self._file = open(self.path, "xb")
            self._wave = wave.open(self._file, "wb")
            self._wave.setnchannels(1)
            self._wave.setsampwidth(2)
            self._wave.setframerate(RATE)
        except OSError as exc:
            self.source.close()
            raise RecordError(f"Không tạo được tệp ghi âm trong thư mục: {self.path.parent}") from exc
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _write(self, data: bytes):
        if not data:
            return
        self.level = level_of(data)
        self.peak = max(self.peak, self.level)
        if not self.paused:
            self._wave.writeframes(data)   # cập nhật luôn phần đầu tệp WAV
            self._file.flush()
            self._bytes += len(data)

    def _loop(self):
        last = checked = time.monotonic()
        try:
            while not self._stop.wait(0.03):
                data = self.source.read()
                now = time.monotonic()
                if data:
                    last = now
                    self._write(data)
                elif now - last > 4:
                    raise RecordError("Micro ngừng gửi âm thanh (có thể đã bị rút ra).")
                if now - checked > 10:
                    checked = now
                    if shutil.disk_usage(self.path.parent).free < MIN_FREE_BYTES:
                        raise RecordError("Ổ đĩa gần đầy, đã tự dừng thu âm.")
            self._write(self.source.drain())
        except RecordError as exc:
            self.error = str(exc)
        except Exception as exc:
            log.exception("Lỗi khi thu âm")
            self.error = f"Lỗi khi thu âm: {exc}"
        finally:
            try:
                self.source.close()
                self._wave.close()
                self._file.close()
            except OSError:
                log.exception("Không đóng được tệp ghi âm")
            self.level = 0.0

    def stop(self) -> Path:
        self._stop.set()
        if self._thread:
            self._thread.join(5)
        return self.path

    def discard(self):
        self.stop()
        self.path.unlink(missing_ok=True)
