"""Hằng số, đường dẫn và danh mục lựa chọn dùng chung."""
import os
import sys
from pathlib import Path

# Thông tin liên hệ hiển thị trong hộp thoại "Giới thiệu". Điền vào khi phát hành.
CONTACT_EMAIL = ""
CONTACT_PHONE = ""
CONTACT_WEBSITE = ""
OWNER = "Thầy Nguyễn Thanh Liêm"

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".wmv", ".flv", ".m4v"}
MEDIA_EXTS = AUDIO_EXTS | VIDEO_EXTS

# (mã, nhãn, RAM tối thiểu GB, dung lượng tải xấp xỉ MB, ghi chú)
MODELS = [
    ("tiny", "Tiny", 2, 75, "Rất nhanh, độ chính xác thấp"),
    ("base", "Base", 3, 145, "Nhanh, kém chính xác"),
    ("small", "Small", 4, 485, "Nhẹ, đủ dùng khi máy yếu"),
    ("medium", "Medium", 8, 1530, "Chính xác hơn, chậm hơn"),
    ("large-v3-turbo", "Turbo", 6, 1620, "Chính xác cao, khuyên dùng cho tiếng Việt"),
    ("large-v3", "Large", 12, 3090, "Chính xác nhất, rất chậm trên CPU"),
]
DEFAULT_MODEL = "small"
BEST_MODEL = "large-v3-turbo"      # dùng làm mặc định khi đã có sẵn trên máy

# (khóa, nhãn, mã Whisper, câu gợi ý ban đầu)
LANGUAGES = [
    ("auto", "Tự động phát hiện", None, None),
    ("vi", "Tiếng Việt", "vi", None),
    ("en", "Tiếng Anh", "en", None),
    ("zh-hans", "Tiếng Trung (Giản thể)", "zh", "以下是普通话的句子。"),
    ("zh-hant", "Tiếng Trung (Phồn thể)", "zh", "以下是繁體中文的句子。"),
    ("fr", "Tiếng Pháp", "fr", None),
    ("de", "Tiếng Đức", "de", None),
    ("es", "Tiếng Tây Ban Nha", "es", None),
    ("ja", "Tiếng Nhật", "ja", None),
    ("ko", "Tiếng Hàn", "ko", None),
    ("ru", "Tiếng Nga", "ru", None),
    ("th", "Tiếng Thái", "th", None),
    ("lo", "Tiếng Lào", "lo", None),
    ("km", "Tiếng Khmer", "km", None),
    ("id", "Tiếng Indonesia", "id", None),
    ("it", "Tiếng Ý", "it", None),
    ("pt", "Tiếng Bồ Đào Nha", "pt", None),
]

LANGUAGE_NAMES = {code: label for _k, label, code, _p in LANGUAGES if code}
LANGUAGE_NAMES["zh"] = "Tiếng Trung"

FORMATS = ["txt", "docx", "srt"]


def resource_dir() -> Path:
    """Thư mục chứa assets (khác nhau giữa chạy mã nguồn và bản đóng gói)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    return Path(__file__).resolve().parent.parent


def bundled_models_dir() -> Path:
    """Mô hình được bộ cài đặt chép sẵn cạnh tệp .exe."""
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else resource_dir()
    return base / "models"


def data_dir() -> Path:
    """Thư mục dữ liệu của người dùng: mô hình AI và nhật ký."""
    override = os.environ.get("AITRANSCRIBE_DATA")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "AITranscribe"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "AITranscribe"
    else:
        base = Path.home() / ".local" / "share" / "AITranscribe"
    base.mkdir(parents=True, exist_ok=True)
    return base
