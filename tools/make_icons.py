"""Sinh bộ tài sản đồ họa: logo .svg, .png nhiều cỡ, favicon, .ico (Windows), .icns (macOS)."""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QGuiApplication

from aitranscribe.ui import icons

OUT = ROOT / "assets" / "icons"


def png_bytes(data: bytes, size: int) -> bytes:
    store = QByteArray()
    buffer = QBuffer(store)
    buffer.open(QIODevice.WriteOnly)
    icons.render(data, size, 1.0).toImage().save(buffer, "PNG")
    return bytes(store)


def app_png(size: int) -> bytes:
    return png_bytes(icons.logo_svg(background=size > 32, simple=size <= 24), size)


def write_ico(path: Path, sizes):
    images = [app_png(s) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for size, image in zip(sizes, images):
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(image), offset)
        offset += len(image)
    path.write_bytes(header + entries + b"".join(images))


def write_icns(path: Path):
    chunks = b""
    for kind, size in (("icp4", 16), ("icp5", 32), ("ic07", 128), ("ic08", 256), ("ic09", 512), ("ic10", 1024)):
        image = app_png(size)
        chunks += kind.encode() + struct.pack(">I", len(image) + 8) + image
    path.write_bytes(b"icns" + struct.pack(">I", len(chunks) + 8) + chunks)


def main():
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "logo.svg").write_bytes(icons.logo_svg())
    (OUT / "app-icon.svg").write_bytes(icons.logo_svg(background=True))
    for size in (256, 512, 1024):
        (OUT / f"logo-{size}.png").write_bytes(png_bytes(icons.logo_svg(), size))
    for size in (16, 32):
        (OUT / f"favicon-{size}.png").write_bytes(png_bytes(icons.logo_svg(simple=True), size))
    write_ico(OUT / "app.ico", [16, 24, 32, 48, 64, 128, 256])
    write_icns(OUT / "app.icns")
    print("Đã tạo biểu tượng tại", OUT)


if __name__ == "__main__":
    main()
