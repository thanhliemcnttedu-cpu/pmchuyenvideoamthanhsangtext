"""Vẽ ảnh cho trình cài đặt (băng dọc và biểu tượng nhỏ) ở nhiều mức DPI."""
import math
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QGuiApplication, QImage, QLinearGradient, QPainter,
                           QPen, QRadialGradient)

from aitranscribe import __version__
from aitranscribe.ui import icons

OUT = ROOT / "installer" / "art"
FAMILY = "Be Vietnam Pro"
SCALES = (1, 2, 3)


def font(size, weight=QFont.Medium):
    f = QFont(FAMILY)
    f.setPixelSize(size)
    f.setWeight(weight)
    return f


def side(scale):
    """Băng dọc 164×314 (100% DPI): nền xanh đêm, lưới, sóng âm biến thành dòng chữ."""
    w, h = 164, 314
    image = QImage(w * scale, h * scale, QImage.Format_ARGB32)
    p = QPainter(image)
    p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    p.scale(scale, scale)
    base = QLinearGradient(0, 0, w, h)
    base.setColorAt(0, QColor("#0B1B33"))
    base.setColorAt(0.6, QColor("#0D2B4E"))
    base.setColorAt(1, QColor("#0A4A57"))
    p.fillRect(QRectF(0, 0, w, h), base)
    p.setPen(QPen(QColor(255, 255, 255, 12), 0.5))
    for x in range(0, w, 16):
        p.drawLine(x, 0, x, h)
    for y in range(0, h, 16):
        p.drawLine(0, y, w, y)
    glow = QRadialGradient(QPointF(82, 74), 90)
    glow.setColorAt(0, QColor(77, 171, 247, 90))
    glow.setColorAt(1, QColor(77, 171, 247, 0))
    p.fillRect(QRectF(0, 0, w, 170), glow)

    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(50, 42, 64, 64), 18, 18)
    p.drawPixmap(QRectF(56, 48, 52, 52).toRect(), icons.render(icons.logo_svg(), 52 * scale))

    p.setPen(QColor("#FFFFFF"))
    p.setFont(font(17, QFont.Bold))
    p.drawText(QRectF(0, 118, w, 24), Qt.AlignCenter, "AI Transcribe")
    p.setPen(QColor("#8CE9D2"))
    p.setFont(font(10))
    p.drawText(QRectF(0, 140, w, 16), Qt.AlignCenter, "Âm thanh & video thành chữ")

    p.setPen(Qt.NoPen)
    for i in range(29):
        x = 12 + i * 4.9
        height = 6 + 40 * abs(math.sin(i * 0.55)) * math.sin(math.pi * (i + 1) / 30)
        color = QColor("#4DABF7" if i % 2 else "#20C997")
        p.setBrush(color)
        p.drawRoundedRect(QRectF(x, 194 - height / 2, 2.6, height), 1.3, 1.3)
    for row, length in enumerate((112, 128, 86)):
        p.setBrush(QColor(255, 255, 255, 70 - row * 15))
        p.drawRoundedRect(QRectF(18, 230 + row * 12, length, 4), 2, 2)

    p.setPen(QPen(QColor(255, 255, 255, 40), 1))
    p.setBrush(QColor(255, 255, 255, 16))
    p.drawRoundedRect(QRectF(44, 276, 76, 20), 10, 10)
    p.setPen(QColor("#FFFFFF"))
    p.setFont(font(10, QFont.DemiBold))
    p.drawText(QRectF(44, 276, 76, 20), Qt.AlignCenter, f"v{__version__}")
    p.end()
    image.save(str(OUT / f"side-{scale}.png"))


def small(scale):
    size = 58
    image = QImage(size * scale, size * scale, QImage.Format_ARGB32)
    image.fill(Qt.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(scale, scale)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(3, 3, 52, 52), 14, 14)
    p.drawPixmap(QRectF(8, 8, 42, 42).toRect(), icons.render(icons.logo_svg(), 42 * scale))
    p.end()
    image.save(str(OUT / f"small-{scale}.png"))


def main():
    app = QGuiApplication.instance() or QGuiApplication(sys.argv)
    for ttf in (ROOT / "assets" / "fonts").glob("*.ttf"):
        QFontDatabase.addApplicationFont(str(ttf))
    OUT.mkdir(parents=True, exist_ok=True)
    for scale in SCALES:
        side(scale)
        small(scale)
    print("Đã vẽ ảnh trình cài đặt vào", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
