"""Khởi động ứng dụng."""
import faulthandler
import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from . import APP_NAME, __version__
from .config import data_dir


def setup_logging():
    folder = data_dir() / "logs"
    folder.mkdir(exist_ok=True)
    handler = RotatingFileHandler(folder / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger = logging.getLogger("aitranscribe")
    logger.setLevel(logging.INFO)
    logger.addHandler(handler)
    crash = open(folder / "crash.log", "a", encoding="utf-8")
    faulthandler.enable(crash)
    sys.excepthook = lambda *info: logger.error("Lỗi chưa xử lý", exc_info=info)
    return crash


def transcribe_cli(paths) -> int:
    """Chuyển đổi không cần giao diện:  --transcribe tệp1 [tệp2...]  (mô hình mặc định, xuất .txt)."""
    from .engine import Options, Transcriber, default_model

    transcriber, failed = Transcriber(), 0
    log = logging.getLogger("aitranscribe")
    for path in paths:
        try:
            result = transcriber.run(path, Options(model=default_model()))
            log.info("Đã chuyển: %s -> %s", path, result.output)
            print(result.output)
        except Exception:
            failed += 1
            log.exception("Không chuyển được %s", path)
            print(f"Lỗi: {path}", file=sys.stderr)
    return 1 if failed or not paths else 0


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    # bản đóng gói chạy không có console
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    crash = setup_logging()  # giữ tệp mở cho faulthandler
    if len(argv) > 1 and argv[1] == "--transcribe":
        return transcribe_cli(argv[2:])

    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AITranscribe.Desktop")

    from PySide6.QtWidgets import QApplication

    from .ui import icons, theme
    from .ui.main_window import MainWindow

    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")
    theme.load_fonts(app)
    app.setStyleSheet(theme.stylesheet())
    app.setWindowIcon(icons.app_icon())
    window = MainWindow()
    window.show()
    if len(argv) > 1:  # kéo tệp thả lên biểu tượng phần mềm
        window.add_paths(argv[1:])
    code = app.exec()
    logging.shutdown()
    if window.worker and window.worker.isRunning():
        os._exit(code)  # luồng đang tải mô hình không ngắt được giữa chừng
    crash.flush()
    return code
