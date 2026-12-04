"""Thành phần giao diện tự vẽ: vòng xoay, trình theo dõi bước, thanh tiến trình, vùng thả, toast."""
import math

from PySide6.QtCore import QEvent, QObject, QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QToolButton,
                               QVBoxLayout, QWidget)

from ..progress import Smooth, clock_text, span_text
from . import icons, theme


class Ticker(QObject):
    """Một bộ đếm nhịp chung cho mọi hiệu ứng, chỉ vẽ lại widget đang hiển thị."""
    tick = Signal()
    _instance = None

    def __init__(self):
        super().__init__()
        self.phase = 0
        timer = QTimer(self)
        timer.timeout.connect(self._advance)
        timer.start(50)

    def _advance(self):
        self.phase = (self.phase + 1) % 7200
        self.tick.emit()

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance


class Animated(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ticker = Ticker.get()
        self.ticker.tick.connect(self._on_tick)

    def animating(self) -> bool:
        return True

    def _on_tick(self):
        if self.animating() and self.isVisible() and not self.visibleRegion().isEmpty():
            self.update()


def draw_spinner(p: QPainter, center: QPointF, radius: float, color: str, phase: int):
    p.save()
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(theme.BORDER), 2.2))
    p.drawEllipse(center, radius, radius)
    pen = QPen(QColor(color), 2.2)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    rect = QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius)
    p.drawArc(rect, -phase * 18 * 16, 100 * 16)
    p.restore()


class Spinner(Animated):
    def __init__(self, color=theme.FAINT, size=18, parent=None):
        super().__init__(parent)
        self.color = color
        self.setFixedSize(size, size)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        draw_spinner(p, QPointF(self.width() / 2, self.height() / 2), self.width() / 2 - 2,
                     self.color, self.ticker.phase)


class StepTracker(Animated):
    ICONS = ["download", "wave", "sparkle", "doc-pen"]

    def __init__(self, video: bool, parent=None):
        super().__init__(parent)
        self.labels = ["Đang tách tiếng khỏi video" if video else "Đang tải âm thanh",
                       "Đang tách giọng nói", "Đang nhận diện AI", "Đang hoàn thiện text"]
        self.current, self.detail, self.failed = 0, "", False
        self.setFixedHeight(66)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_step(self, index: int, detail: str = ""):
        self.current, self.detail, self.failed = index, detail, False
        self.update()

    def fail(self):
        self.failed = True
        self.update()

    def animating(self):
        return not self.failed

    def state(self, i):
        if i < self.current:
            return "done"
        if i == self.current:
            return "error" if self.failed else "active"
        return "pending"

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = len(self.labels)
        cell = self.width() / n
        cy = 19.0
        font = QFont(self.font())
        font.setPixelSize(12)
        font.setWeight(QFont.Medium)
        p.setFont(font)
        metrics = QFontMetrics(font)
        for i, label in enumerate(self.labels):
            state = self.state(i)
            cx = cell * i + cell / 2
            if state == "active":
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.ACCENT_SOFT))
                p.drawRoundedRect(QRectF(cell * i + 4, 2, cell - 8, 62), 10, 10)
            if i < n - 1:
                line = {"done": theme.OK, "active": theme.ACCENT, "error": theme.ERR}.get(state, theme.BORDER)
                p.setPen(QPen(QColor(line), 2, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(cx + 22, cy), QPointF(cx + cell - 22, cy))
            center = QPointF(cx, cy)
            if state == "done":
                self._badge(p, center, theme.OK, "check")
            elif state == "error":
                self._badge(p, center, theme.ERR, "alert")
            elif state == "active":
                draw_spinner(p, center, 13, theme.ACCENT, self.ticker.phase)
                if i == 1:   # sóng âm nhấp nháy
                    p.setOpacity(0.55 + 0.45 * math.sin(self.ticker.phase / 3))
                p.drawPixmap(QPointF(cx - 7, cy - 7), icons.pixmap(self.ICONS[i], theme.ACCENT_TEXT, 14, 2.0))
                p.setOpacity(1)
            else:
                p.setPen(QPen(QColor(theme.BORDER), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(center, 13, 13)
                p.drawPixmap(QPointF(cx - 7, cy - 7), icons.pixmap(self.ICONS[i], theme.FAINT, 14, 1.8))
            color = {"done": theme.TEXT, "active": theme.ACCENT_TEXT, "error": theme.ERR_TEXT}.get(state, theme.MUTED)
            p.setPen(QColor(color))
            text = label
            if state == "active" and self.detail:
                text = f"{label} {self.detail}"
                if metrics.horizontalAdvance(text) > cell - 12:
                    text = f"{label.replace('Đang ', '').capitalize()} {self.detail}"
            text = metrics.elidedText(text, Qt.ElideRight, int(cell - 10))
            p.drawText(QRectF(cell * i, 38, cell, 22), Qt.AlignCenter, text)

    @staticmethod
    def _badge(p, center, color, name):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(center, 12, 12)
        p.drawPixmap(QPointF(center.x() - 8, center.y() - 8), icons.pixmap(name, theme.CARD, 16, 2.4))


def draw_bar(p: QPainter, rect: QRectF, value: float, colors, phase: int, moving: bool):
    """Thanh tiến trình chuyển màu, có vệt sáng chạy khi đang xử lý."""
    p.save()
    radius = rect.height() / 2
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(theme.HOVER))
    p.drawRoundedRect(rect, radius, radius)
    if value > 0:
        fill = QRectF(rect.x(), rect.y(), max(rect.height(), rect.width() * value), rect.height())
        gradient = QLinearGradient(fill.topLeft(), fill.topRight())
        gradient.setColorAt(0, QColor(colors[0]))
        gradient.setColorAt(1, QColor(colors[1]))
        p.setBrush(gradient)
        p.drawRoundedRect(fill, radius, radius)
        if moving:
            clip = QPainterPath()
            clip.addRoundedRect(fill, radius, radius)
            p.setClipPath(clip)
            width = 90.0
            x = fill.x() - width + (phase * 9) % int(fill.width() + 2 * width)
            shine = QLinearGradient(x, 0, x + width, 0)
            shine.setColorAt(0, QColor(255, 255, 255, 0))
            shine.setColorAt(0.5, QColor(255, 255, 255, 120))
            shine.setColorAt(1, QColor(255, 255, 255, 0))
            p.setBrush(shine)
            p.drawRect(QRectF(x, fill.y(), width, fill.height()))
    p.restore()


def bar_colors(error=False, finished=False):
    if error:
        return "#FF8787", theme.ERR
    if finished:
        return theme.TEAL, theme.OK
    return theme.ACCENT, theme.TEAL


def text_font(widget, size, weight=QFont.Medium) -> QFont:
    font = QFont(widget.font())
    font.setPixelSize(size)
    font.setWeight(weight)
    return font


class FileMeter(Animated):
    """Tiến độ của một tệp: phần trăm, thời gian đã chạy và còn lại."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.smooth = Smooth()
        self.failed = False
        self.setFixedHeight(40)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def start(self):
        self.smooth.reset()
        self.failed = False
        self.update()

    def animating(self):
        return not self.failed

    def text(self) -> str:
        parts = [f"Đã chạy {clock_text(self.smooth.elapsed())}"]
        left = self.smooth.remaining()
        if left >= 0:
            parts.append(f"còn khoảng {span_text(left)}")
        return "  ·  ".join(parts)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        value = self.smooth.value()
        p.setFont(text_font(self, 20, QFont.Bold))
        p.setPen(QColor(theme.ACCENT_TEXT))
        p.drawText(QRectF(0, 0, 74, self.height()), Qt.AlignLeft | Qt.AlignVCenter, f"{int(value * 100)}%")
        draw_bar(p, QRectF(76, 6, self.width() - 78, 10), value, bar_colors(),
                 self.ticker.phase, True)
        p.setFont(text_font(self, 12))
        p.setPen(QColor(theme.MUTED))
        p.drawText(QRectF(76, 20, self.width() - 78, 18), Qt.AlignLeft | Qt.AlignVCenter, self.text())


class GlobalProgress(Animated):
    """Tiến độ cả lượt chuyển đổi."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.value, self.error, self.finished, self.caption = 0.0, False, False, ""
        self.setFixedHeight(48)

    def set_state(self, value: float, error: bool = False, finished: bool = False, caption: str = ""):
        self.value, self.error, self.finished = max(0.0, min(1.0, value)), error, finished
        self.caption = caption
        self.update()

    def animating(self):
        return not self.finished

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        width = self.width()
        p.setFont(text_font(self, 12))
        p.setPen(QColor(theme.MUTED))
        caption = QFontMetrics(p.font()).elidedText(self.caption, Qt.ElideRight, max(10, width - 120))
        p.drawText(QRectF(20, 4, width - 120, 20), Qt.AlignLeft | Qt.AlignVCenter, caption)
        p.setFont(text_font(self, 16, QFont.Bold))
        p.setPen(QColor(theme.ERR_TEXT if self.error else theme.OK_TEXT if self.finished else theme.ACCENT_TEXT))
        p.drawText(QRectF(width - 90, 2, 70, 24), Qt.AlignRight | Qt.AlignVCenter, f"{int(self.value * 100)}%")
        draw_bar(p, QRectF(20, 30, width - 40, 10), self.value, bar_colors(self.error, self.finished),
                 self.ticker.phase, not self.finished)


class SoftCard(QWidget):
    """Thẻ bo góc 12px, bóng đổ nhẹ tự vẽ (rẻ hơn hiệu ứng đổ bóng khi danh sách dài)."""
    SHADOW = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        self.hovered = False
        self.fill, self.hover_fill, self.edge = theme.CARD, theme.HOVER, theme.HOVER

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        m = self.SHADOW
        body = QRectF(self.rect()).adjusted(m, m - 2, -m, -m - 2)
        p.setPen(Qt.NoPen)
        for i in range(m, 0, -1):
            p.setBrush(QColor(52, 58, 64, 5))
            p.drawRoundedRect(body.adjusted(-i, -i + 2, i, i + 2), 12 + i, 12 + i)
        p.setBrush(QColor(self.hover_fill if self.hovered else self.fill))
        p.setPen(QPen(QColor(self.edge), 1))
        p.drawRoundedRect(body, 12, 12)

    def event(self, e):
        if e.type() in (QEvent.Enter, QEvent.Leave):
            self.hovered = e.type() == QEvent.Enter
            self.on_hover()
            self.update()
        return super().event(e)

    def on_hover(self):
        pass


class ElidedLabel(QLabel):
    """Cắt giữa tên dài để giữ lại phần đuôi tệp."""

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self.full = text
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(60)
        super().setText(text)

    def setText(self, text):
        self.full = text
        self._elide()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.FontChange:
            self._elide()

    def _elide(self):
        super().setText(self.fontMetrics().elidedText(self.full, Qt.ElideMiddle, max(10, self.width() - 2)))


def tool_button(name: str, tip: str, slot, color=theme.MUTED, size=20) -> QToolButton:
    b = QToolButton()
    b.setIcon(icons.icon(name, color, size))
    b.setIconSize(QSize(size, size))
    b.setToolTip(tip)
    b.setAccessibleName(tip)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda: slot())
    return b


def button(text: str, slot=None, kind: str = "", icon_name: str = "") -> QPushButton:
    b = QPushButton(text)
    b.setCursor(Qt.PointingHandCursor)
    if kind:
        b.setProperty("kind", kind)
    if icon_name:
        color = theme.CARD if kind in ("primary", "danger") else theme.ACCENT_TEXT if kind else theme.MUTED
        b.setIcon(icons.icon(icon_name, color, 16))
        b.setIconSize(QSize(16, 16))
    if slot:
        b.clicked.connect(lambda: slot())
    return b


def label(text: str, role: str = "", wrap: bool = False) -> QLabel:
    w = QLabel(text)
    if role:
        w.setProperty("role", role)
    w.setWordWrap(wrap)
    return w


class DropZone(QWidget):
    """Vùng kéo thả viền đứt nét; bản lớn cho trạng thái trống, bản nhỏ nằm trên hàng đợi."""
    choose_files = Signal()
    choose_folder = Signal()
    record = Signal()

    def __init__(self, compact: bool, parent=None):
        super().__init__(parent)
        self.compact, self.dragging, self.hovered = compact, False, False
        self.setCursor(Qt.PointingHandCursor)
        files = button("Chọn tệp...", self.choose_files.emit, "primary", "file-add")
        folder = button("Chọn thư mục...", self.choose_folder.emit, "", "folders")
        mic = button("Thu âm trực tiếp", self.record.emit, "", "mic")
        self.buttons = (files, folder, mic)
        cloud = QLabel()
        cloud.setPixmap(icons.pixmap("cloud", theme.MUTED, 30 if compact else 66, 1.4 if compact else 1.2))
        if compact:
            row = QHBoxLayout(self)
            row.setContentsMargins(22, 10, 14, 10)
            row.setSpacing(12)
            row.addWidget(cloud)
            text = label("Kéo thả thêm tệp hoặc thư mục vào đây", "muted")
            text.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            row.addWidget(text, 1)
            row.addWidget(files)
            row.addWidget(folder)
            row.addWidget(mic)
            self.setFixedHeight(64)
        else:
            col = QVBoxLayout(self)
            col.setContentsMargins(30, 30, 30, 30)
            col.setSpacing(10)
            col.addStretch(1)
            col.addWidget(cloud, 0, Qt.AlignCenter)
            title = label("Kéo và thả tệp âm thanh/video vào đây", "h2", True)
            title.setAlignment(Qt.AlignCenter)
            col.addWidget(title)
            sub = label("Hoặc nhấn nút 'Chọn tệp' bên dưới", "muted", True)
            sub.setAlignment(Qt.AlignCenter)
            col.addWidget(sub)
            row = QHBoxLayout()
            row.addStretch(1)
            for b in self.buttons:
                b.setMinimumHeight(40)
                row.addWidget(b)
            row.addStretch(1)
            col.addSpacing(8)
            col.addLayout(row)
            hint = label("MP3 · WAV · M4A · AAC · FLAC · OGG · MP4 · MOV · AVI · MKV · WEBM", "caption", True)
            hint.setAlignment(Qt.AlignCenter)
            col.addSpacing(8)
            col.addWidget(hint)
            col.addStretch(1)
            self.setMinimumHeight(300)

    def set_dragging(self, value: bool):
        self.dragging = value
        self.update()

    def event(self, e):
        if e.type() in (QEvent.Enter, QEvent.Leave):
            self.hovered = e.type() == QEvent.Enter
            self.update()
        return super().event(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled() and self.rect().contains(e.position().toPoint()):
            self.choose_files.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        active = self.dragging or (self.hovered and self.isEnabled())
        p.setBrush(QColor(theme.ACCENT_SOFT if self.dragging else (theme.CARD if active else theme.SOFT)))
        pen = QPen(QColor(theme.ACCENT if active else "#CED4DA"), 1.6, Qt.CustomDashLine)
        pen.setDashPattern([4, 4])
        p.setPen(pen)
        radius = 12 if self.compact else 24
        p.drawRoundedRect(rect, radius, radius)


class Toast(QFrame):
    def __init__(self, parent, manager, message, kind, duration, action_text, action):
        super().__init__(parent)
        self.manager = manager
        self.setAttribute(Qt.WA_StyledBackground)
        accent = {"ok": theme.OK, "error": theme.ERR}.get(kind, theme.ACCENT)
        self.setStyleSheet(f"Toast {{ background: {theme.CARD}; border: 1px solid {theme.BORDER};"
                           f" border-left: 4px solid {accent}; border-radius: 10px; }}")
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 8, 10)
        row.setSpacing(10)
        if kind == "busy":
            row.addWidget(Spinner(theme.ACCENT, 20))
        else:
            mark = QLabel()
            name = {"ok": "check-circle", "error": "alert"}.get(kind, "info")
            mark.setPixmap(icons.pixmap(name, accent, 22, 2.0))
            row.addWidget(mark)
        text = label(message, wrap=True)
        text.setStyleSheet("font-size: 13px;")
        row.addWidget(text, 1)
        if action_text:
            def run():
                action()
                self.dismiss()
            row.addWidget(button(action_text, run))
        row.addWidget(tool_button("close", "Đóng thông báo", self.dismiss, theme.FAINT, 14))
        self.setFixedWidth(430 if action_text else 380)
        QTimer.singleShot(duration, self, self.dismiss)

    def dismiss(self):
        self.manager.remove(self)


class ToastManager(QObject):
    """Xếp chồng thông báo nổi ở góc dưới bên phải vùng nội dung."""

    def __init__(self, host: QWidget):
        super().__init__(host)
        self.host, self.items = host, []
        host.installEventFilter(self)

    def show(self, message, kind="info", duration=4000, action_text="", action=None):
        toast = Toast(self.host, self, message, kind, duration, action_text, action)
        self.items.append(toast)
        while len(self.items) > 3:
            self.remove(self.items[0])
        toast.show()
        self.arrange()
        return toast

    def remove(self, toast):
        if toast in self.items:
            self.items.remove(toast)
            toast.hide()
            toast.deleteLater()
            self.arrange()

    def arrange(self):
        y = self.host.height() - 12
        for toast in reversed(self.items):
            toast.layout().activate()
            h = toast.layout().totalHeightForWidth(toast.width())
            toast.resize(toast.width(), max(h, toast.sizeHint().height()) if h < 0 else h)
            y -= toast.height()
            toast.move(self.host.width() - toast.width() - 16, y)
            toast.raise_()
            y -= 8

    def eventFilter(self, obj, event):
        if obj is self.host and event.type() == QEvent.Resize:
            self.arrange()
        return False
