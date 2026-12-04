"""Lọc, quét đệ quy và khử trùng lặp tệp đầu vào."""
import os
import stat
from pathlib import Path

from .config import MEDIA_EXTS, VIDEO_EXTS

SYSTEM_FILES = {"thumbs.db", "desktop.ini", ".ds_store"}


def is_hidden(path: Path) -> bool:
    name = path.name
    if name.startswith(".") or name.startswith("~$") or name.lower() in SYSTEM_FILES:
        return True
    try:
        attrs = getattr(path.stat(), "st_file_attributes", 0)
    except OSError:
        return False
    hidden = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0) | getattr(stat, "FILE_ATTRIBUTE_SYSTEM", 0)
    return bool(attrs & hidden)


def is_media(path) -> bool:
    return Path(path).suffix.lower() in MEDIA_EXTS


def is_video(path) -> bool:
    return Path(path).suffix.lower() in VIDEO_EXTS


def path_key(path) -> str:
    """Khóa so sánh đường dẫn, dùng để loại tệp trùng."""
    return os.path.normcase(os.path.realpath(str(path)))


def scan_folder(folder) -> list:
    """Quét đệ quy, trả về các tệp âm thanh/video hợp lệ, bỏ tệp và thư mục ẩn."""
    found = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted((d for d in dirs if not is_hidden(Path(root) / d)), key=str.lower)
        for name in sorted(files, key=str.lower):
            p = Path(root) / name
            if is_media(p) and not is_hidden(p):
                found.append(p)
    return found


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{n} B"
