"""Bảng màu "Soft Tech", phông Be Vietnam Pro và bảng kiểu QSS."""
import logging

from PySide6.QtGui import QFont, QFontDatabase

from ..config import data_dir, resource_dir

BG = "#F8F9FA"
CARD = "#FFFFFF"
SOFT = "#F1F3F5"
HOVER = "#E9ECEF"
BORDER = "#DEE2E6"
TEXT = "#343A40"
MUTED = "#6C757D"
FAINT = "#ADB5BD"
ACCENT = "#4DABF7"
ACCENT_HOVER = "#339AF0"
ACCENT_DOWN = "#228BE6"
ACCENT_SOFT = "#E7F5FF"
ACCENT_TEXT = "#1C7ED6"
TEAL = "#20C997"
OK = "#40C057"
OK_SOFT = "#EBFBEE"
OK_TEXT = "#2B8A3E"
ERR = "#FA5252"
ERR_SOFT = "#FFF0F0"
ERR_TEXT = "#C92A2A"

FONT_FAMILY = "Be Vietnam Pro"


def load_fonts(app):
    folder = resource_dir() / "assets" / "fonts"
    for ttf in folder.glob("*.ttf"):
        if QFontDatabase.addApplicationFont(str(ttf)) < 0:
            logging.getLogger("aitranscribe").warning("Không nạp được phông %s", ttf)
    font = QFont(FONT_FAMILY)
    font.setPixelSize(14)
    font.setHintingPreference(QFont.PreferNoHinting)
    app.setFont(font)


def stylesheet() -> str:
    from .icons import write_asset

    cache = data_dir() / "ui"
    chevron = write_asset(cache, "chevron", MUTED)
    check = write_asset(cache, "check", CARD)
    return f"""
* {{ font-family: "{FONT_FAMILY}"; color: {TEXT}; outline: none; }}
QWidget {{ font-size: 14px; }}
QDialog {{ background: {BG}; }}
QToolTip {{ background: {TEXT}; color: {CARD}; border: none; padding: 6px 10px; font-size: 12px; }}
QLabel {{ background: transparent; }}
QLabel[role="h1"] {{ font-size: 24px; font-weight: 700; }}
QLabel[role="h2"] {{ font-size: 18px; font-weight: 600; }}
QLabel[role="title"] {{ font-size: 14px; font-weight: 600; }}
QLabel[role="muted"] {{ color: {MUTED}; }}
QLabel[role="caption"] {{ color: {MUTED}; font-size: 12px; font-weight: 500; }}

QPushButton {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 8px;
    padding: 7px 14px; font-size: 12px; font-weight: 500; }}
QPushButton:hover {{ background: {HOVER}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {FAINT}; background: {SOFT}; border-color: {HOVER}; }}
QPushButton[kind="primary"] {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: {CARD};
    border-radius: 12px; font-weight: 600; }}
QPushButton[kind="primary"]:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton[kind="primary"]:pressed {{ background: {ACCENT_DOWN}; }}
QPushButton[kind="primary"]:focus {{ border-color: {ACCENT_DOWN}; }}
QPushButton[kind="primary"]:disabled {{ background: #C5DDF1; border-color: #C5DDF1; color: {BG}; }}
QPushButton[kind="danger"] {{ background: {ERR}; border: 1px solid {ERR}; color: {CARD};
    border-radius: 12px; font-weight: 600; }}
QPushButton[kind="danger"]:hover {{ background: #F03E3E; }}
QPushButton[kind="danger"]:disabled {{ background: #FFC9C9; border-color: #FFC9C9; }}
QPushButton#start {{ font-size: 14px; padding: 0 26px; min-height: 44px; }}

QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 8px; padding: 6px; }}
QToolButton:hover {{ background: {HOVER}; }}
QToolButton:pressed {{ background: {BORDER}; }}
QToolButton:focus {{ border-color: {ACCENT}; }}

QComboBox {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 6px; padding: 0 10px;
    min-height: 34px; font-size: 13px; }}
QComboBox:hover, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox:disabled {{ color: {FAINT}; background: {SOFT}; border-color: {BORDER}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox::down-arrow {{ image: url("{chevron}"); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{ background: {CARD}; border: 1px solid {BORDER}; padding: 4px;
    selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT}; }}

QLineEdit {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 4px; padding: 0 10px;
    min-height: 34px; font-size: 13px; }}
QLineEdit:disabled {{ color: {FAINT}; background: {SOFT}; }}
QPushButton[kind="link"] {{ background: transparent; border: 1px solid transparent; color: {ACCENT_TEXT};
    padding: 4px 8px; }}
QPushButton[kind="link"]:hover {{ background: {ACCENT_SOFT}; }}
QPushButton[kind="link"]:disabled {{ color: {FAINT}; background: transparent; }}
QPlainTextEdit {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; padding: 10px;
    font-size: 14px; selection-background-color: #A5D8FF; selection-color: {TEXT}; }}

QCheckBox {{ spacing: 8px; font-size: 12px; font-weight: 500; background: transparent; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border-radius: 4px; border: 1px solid {FAINT};
    background: {CARD}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url("{check}"); }}
QCheckBox::indicator:disabled {{ background: {HOVER}; border-color: {BORDER}; }}
QCheckBox:disabled {{ color: {FAINT}; }}

#segment {{ background: {HOVER}; border-radius: 8px; }}
#segment QPushButton {{ background: transparent; border: 1px solid transparent; border-radius: 6px;
    padding: 0 12px; min-height: 28px; }}
#segment QPushButton:checked {{ background: {CARD}; border-color: {BORDER}; color: {ACCENT_TEXT}; font-weight: 600; }}
#segment QPushButton:focus {{ border-color: {ACCENT}; }}
#segment QPushButton:disabled {{ color: {FAINT}; }}

#titleBar {{ background: {SOFT}; border-bottom: 1px solid {HOVER}; }}
#controlPanel {{ background: {SOFT}; border-top: 1px solid {BORDER}; }}
#completion {{ background: {OK_SOFT}; border-radius: 12px; }}
#completion[error="true"] {{ background: {ERR_SOFT}; }}

QScrollArea, #queueHost {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 3px; min-height: 36px; }}
QScrollBar::handle:vertical:hover {{ background: {FAINT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""
