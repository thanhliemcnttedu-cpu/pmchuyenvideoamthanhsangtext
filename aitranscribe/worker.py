"""Luồng nền xử lý tuần tự hàng đợi, giao tiếp với giao diện bằng Signal."""
import logging
import threading

from PySide6.QtCore import QThread, Signal

from .engine import Cancelled, TranscribeError

log = logging.getLogger("aitranscribe")


class Worker(QThread):
    file_started = Signal(str)
    step = Signal(str, int, str)
    status = Signal(str, str)           # (khóa tệp, thông báo về mô hình)
    progress = Signal(str, float, float, float, float)  # (khóa, đã đạt, mốc kế, số giây, còn lại)
    file_done = Signal(str, object)
    file_failed = Signal(str, str)
    file_stopped = Signal(str)
    batch_done = Signal(int, int, bool)  # (thành công, lỗi, người dùng dừng)

    def __init__(self, transcriber, jobs, options, parent=None):
        """jobs: danh sách (khóa, đường dẫn)."""
        super().__init__(parent)
        self.transcriber, self.jobs, self.options = transcriber, list(jobs), options
        self._stop_all = threading.Event()
        self._skip = threading.Event()
        self._current = None

    def stop_all(self):
        self._stop_all.set()
        self._skip.set()

    def stop_file(self, key):
        if key == self._current:
            self._skip.set()

    def run(self):
        ok, failed = 0, 0
        for key, path in self.jobs:
            if self._stop_all.is_set():
                break
            self._skip = skip = threading.Event()
            self._current = key
            if self._stop_all.is_set():
                break
            self.file_started.emit(key)
            try:
                result = self.transcriber.run(
                    path, self.options,
                    on_step=lambda s, d="", k=key: self.step.emit(k, s, d),
                    on_progress=lambda *a, k=key: self.progress.emit(k, *a), cancel=skip,
                    on_status=lambda m, k=key: self.status.emit(k, m),
                )
            except Cancelled:
                self.file_stopped.emit(key)
            except TranscribeError as exc:
                failed += 1
                log.error("Lỗi tệp %s: %s", path, exc)
                self.file_failed.emit(key, str(exc))
            except MemoryError:
                failed += 1
                log.exception("Hết bộ nhớ khi xử lý %s", path)
                self.file_failed.emit(key, "Máy không đủ RAM. Hãy chọn mô hình nhỏ hơn.")
            except Exception as exc:  # một tệp lỗi không được làm dừng cả hàng đợi
                failed += 1
                log.exception("Lỗi không mong đợi khi xử lý %s", path)
                self.file_failed.emit(key, f"Lỗi không mong đợi: {exc}")
            else:
                ok += 1
                log.info("Đã chuyển xong %s sau %.1f giây (mô hình %s)", path, result.elapsed,
                         self.options.model)
                self.file_done.emit(key, result)
        self.batch_done.emit(ok, failed, self._stop_all.is_set())
