"""Bộ icon nét mảnh (SVG tự vẽ) và logo sóng âm + chữ T."""
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

PATHS = {
    "audio": '<path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12"/>',
    "video": '<rect x="2.5" y="6" width="13" height="12" rx="2.5"/><path d="m15.5 11 6-3.5v9l-6-3.5"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2.5h8a2 2 0 0 1 2 2V17a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "folders": '<path d="M7 6a2 2 0 0 1 2-2h3l2 2h5a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2z"/><path d="M3 8v10a2 2 0 0 0 2 2h12"/>',
    "file-add": '<path d="M13 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V9z"/><path d="M13 3v6h6M12 12v6M9 15h6"/>',
    "cloud": '<path d="M7 18a4.5 4.5 0 0 1-.6-8.96A6 6 0 0 1 18 9.5a4.25 4.25 0 0 1-.5 8.5"/><path d="M12 21v-9M8.5 15.5 12 12l3.5 3.5"/>',
    "download": '<path d="M12 4v11M7.5 10.5 12 15l4.5-4.5M5 19.5h14"/>',
    "wave": '<path d="M4 10v4M8 6v12M12 3v18M16 7v10M20 10v4"/>',
    "sparkle": '<path d="M11 4l1.8 5.2L18 11l-5.2 1.8L11 18l-1.8-5.2L4 11l5.2-1.8zM18.5 3v4M16.5 5h4"/>',
    "doc-pen": '<path d="M12 21H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v4M9 8h6M9 12h4"/><path d="m14 18 5-5 2.2 2.2-5 5H14z"/>',
    "check": '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
    "check-circle": '<circle cx="12" cy="12" r="9"/><path d="m8 12.3 2.8 2.8L16.2 9.6"/>',
    "alert": '<path d="M10.3 4.4 2.7 17.6A2 2 0 0 0 4.4 20.6h15.2a2 2 0 0 0 1.7-3L13.7 4.4a2 2 0 0 0-3.4 0zM12 9.5v4.5M12 17.2v.1"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.8v.1"/>',
    "close": '<path d="M6 6l12 12M18 6 6 18"/>',
    "minimize": '<path d="M5 12h14"/>',
    "maximize": '<rect x="5" y="5" width="14" height="14" rx="1"/>',
    "restore": '<rect x="4.5" y="8.5" width="11" height="11" rx="1"/><path d="M8.5 8.5v-4h11v11h-4"/>',
    "copy": '<rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h2"/>',
    "eye": '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="3"/>',
    "play": '<path d="M8 5.5v13l10.5-6.5z" fill="{color}"/>',
    "stop": '<rect x="6.5" y="6.5" width="11" height="11" rx="2"/>',
    "retry": '<path d="M4.5 12a7.5 7.5 0 1 0 2.4-5.5L4.5 9M4.5 4v5h5"/>',
    "gear": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.8v2.4M12 18.8v2.4M2.8 12h2.4M18.8 12h2.4M5.5 5.5l1.7 1.7M16.8 16.8l1.7 1.7M18.5 5.5l-1.7 1.7M7.2 16.8l-1.7 1.7"/><circle cx="12" cy="12" r="6.6"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6.5 7l1 13h9l1-13M10 11v5M14 11v5"/>',
    "chevron": '<path d="m6 9 6 6 6-6"/>',
    "chevron-up": '<path d="m6 15 6-6 6 6"/>',
    "mic": '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.5 11a6.5 6.5 0 0 0 13 0M12 17.5V21M8.5 21h7"/>',
    "pause": '<path d="M9 5.5v13M15 5.5v13"/>',
    "record": '<circle cx="12" cy="12" r="6.5" fill="{color}"/>',
    "speaker": '<path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15.5 8.5a5 5 0 0 1 0 7"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.5-3.5M4 4v4h4M4 13a8 8 0 0 0 14.5 3.5M20 20v-4h-4"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V8a4 4 0 0 1 8 0v2.5"/>',
}


def svg(name: str, color: str, width: float = 1.7) -> bytes:
    body = PATHS[name].replace("{color}", color)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24" fill="none" '
            f'stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round">'
            f"{body}</svg>").encode()


def logo_svg(background: bool = False, simple: bool = False) -> bytes:
    bars = [(9, 10), (17, 22), (25, 34), (71, 38), (79, 22), (87, 28), (95, 10)]
    if simple:  # bản 16px: ít vạch hơn, nét đậm hơn
        bars = [(14, 24), (30, 40), (70, 40), (86, 24)]
    w = 8 if simple else 4.6
    waves = "".join(f'<rect x="{x - w / 2}" y="{56 - h / 2}" width="{w}" height="{h}" rx="{w / 2}"/>' for x, h in bars)
    t = '<path d="M30 17h40a6.5 6.5 0 0 1 0 13H57v52a7 7 0 0 1-14 0V30H30a6.5 6.5 0 0 1 0-13z"/>'
    bg = ""
    inner = waves + t
    if background:
        bg = ('<rect x="2" y="2" width="96" height="96" rx="23" fill="url(#bg)"/>')
        inner = f'<g transform="translate(8 8) scale(0.84)">{inner}</g>'
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">'
        '<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="10" y1="20" x2="92" y2="80">'
        '<stop offset="0" stop-color="#4dabf7"/><stop offset="1" stop-color="#20C997"/></linearGradient>'
        '<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/>'
        '<stop offset="1" stop-color="#E7F1FA"/></linearGradient></defs>'
        f'{bg}<g fill="url(#g)">{inner}</g></svg>'
    ).encode()


def render(data: bytes, size: int, dpr: float = None) -> QPixmap:
    if dpr is None:
        screen = QGuiApplication.primaryScreen()
        dpr = screen.devicePixelRatio() if screen else 1.0
    pm = QPixmap(round(size * dpr), round(size * dpr))
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(QByteArray(data)).render(painter, QRectF(0, 0, pm.width(), pm.height()))
    painter.end()
    pm.setDevicePixelRatio(dpr)
    return pm


def pixmap(name: str, color: str, size: int = 20, width: float = 1.7) -> QPixmap:
    return render(svg(name, color, width), size)


def icon(name: str, color: str, size: int = 20) -> QIcon:
    result = QIcon(pixmap(name, color, size))
    result.addPixmap(pixmap(name, "#ADB5BD", size), QIcon.Disabled)
    return result


def app_icon() -> QIcon:
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(render(logo_svg(background=size > 32, simple=size <= 24), size, 1.0))
    return result


def write_asset(folder: Path, name: str, color: str) -> str:
    """QSS chỉ đọc được ảnh từ tệp, nên ghi icon ra thư mục dữ liệu."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}-{color.lstrip('#')}.svg"
    path.write_bytes(svg(name, color, 2.4))
    return path.as_posix()
