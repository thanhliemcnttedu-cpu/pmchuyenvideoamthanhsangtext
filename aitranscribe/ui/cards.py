"""Thẻ tệp trong hàng đợi và thẻ tóm tắt thư mục."""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ..config import LANGUAGE_NAMES
from ..media import human_size, is_video, path_key
from ..progress import span_text
from . import icons, theme
from .widgets import ElidedLabel, FileMeter, SoftCard, Spinner, StepTracker, button, label, tool_button

PENDING, RUNNING, DONE, ERROR = "pending", "running", "done", "error"


def icon_tile(name: str, size: int = 44) -> QLabel:
    tile = QLabel()
    tile.setFixedSize(size, size)
    tile.setAlignment(Qt.AlignCenter)
    tile.setPixmap(icons.pixmap(name, theme.MUTED, size // 2 + 2, 1.5))
    tile.setStyleSheet(f"background: {theme.SOFT}; border-radius: 8px;")
    return tile


class FileCard(SoftCard):
    action = Signal(str, object)   # (tên hành động, thẻ)

    def __init__(self, path, parent=None):
        super().__init__(parent)
        self.path = Path(path)
        self.key = path_key(path)
        self.video = is_video(path)
        self.state = PENDING
        self.result = None
        self.error = ""
        self.locked = False
        try:
            self.size_text = human_size(self.path.stat().st_size)
        except OSError:
            self.size_text = "?"

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 12, 16, 16)
        outer.setSpacing(8)
        row = QHBoxLayout()
        row.setSpacing(12)
        outer.addLayout(row)
        row.addWidget(icon_tile("video" if self.video else "audio"))

        info = QVBoxLayout()
        info.setSpacing(1)
        self.name = ElidedLabel(self.path.name)
        self.name.setStyleSheet("font-size: 15px; font-weight: 500;")
        self.name.setToolTip(str(self.path))
        self.meta = ElidedLabel("")
        self.meta.setProperty("role", "caption")
        info.addWidget(self.name)
        info.addWidget(self.meta)
        row.addLayout(info, 1)

        self.wait_spinner = Spinner(theme.FAINT)
        self.status = label("", "caption")
        row.addWidget(self.wait_spinner)
        row.addWidget(self.status)

        self.buttons = {}
        for key, icon_name, tip in (
            ("stop", "stop", "Dừng xử lý tệp này"),
            ("retry", "retry", "Chuyển lại tệp này (dùng thiết lập đang chọn)"),
            ("copy", "copy", "Sao chép văn bản"),
            ("preview", "eye", "Xem trước văn bản"),
            ("download", "download", "Tải văn bản xuống..."),
            ("folder", "folder", "Mở thư mục chứa kết quả"),
            ("remove", "close", "Xóa khỏi hàng đợi"),
        ):
            b = tool_button(icon_name, tip, lambda k=key: self.action.emit(k, self))
            self.buttons[key] = b
            row.addWidget(b)
        # giữ chỗ cho nút X để chữ trạng thái không nhảy khi rê chuột
        policy = self.buttons["remove"].sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.buttons["remove"].setSizePolicy(policy)

        self.done_mark = QLabel()
        self.done_mark.setPixmap(icons.pixmap("check-circle", theme.OK, 26, 2.0))
        row.addWidget(self.done_mark)

        self.tracker = StepTracker(self.video)
        outer.addWidget(self.tracker)
        self.meter = FileMeter()
        outer.addWidget(self.meter)
        self.set_pending()

    # ---- trạng thái ----
    def _apply(self, state):
        self.state = state
        self.fill = theme.ERR_SOFT if state == ERROR else theme.CARD
        self.hover_fill = "#FFE3E3" if state == ERROR else theme.HOVER
        self.edge = "#FFC9C9" if state == ERROR else (theme.ACCENT if state == RUNNING else theme.HOVER)
        color = {DONE: theme.OK_TEXT, ERROR: theme.ERR_TEXT, RUNNING: theme.ACCENT_TEXT}.get(state, theme.MUTED)
        self.status.setStyleSheet(f"color: {color};")
        self.wait_spinner.setVisible(state == PENDING)
        self.done_mark.setVisible(state == DONE)
        self.tracker.setVisible(state in (RUNNING, ERROR))
        self.meter.setVisible(state == RUNNING)
        self._refresh_buttons()
        self.update()

    def _refresh_buttons(self):
        visible = {
            "stop": self.state == RUNNING,
            "retry": self.state in (ERROR, DONE) and not self.locked,
            "copy": self.state == DONE,
            "preview": self.state == DONE,
            "download": self.state == DONE,
            "folder": self.state == DONE,
            "remove": self.state != RUNNING and not self.locked and self.hovered,
        }
        for key, b in self.buttons.items():
            b.setVisible(visible[key])

    def on_hover(self):
        self._refresh_buttons()

    def set_locked(self, locked: bool):
        self.locked = locked
        self._refresh_buttons()

    def set_pending(self, note: str = ""):
        self.result, self.error = None, ""
        self.status.setText("Đang chờ")
        self.status.setToolTip("")
        self.meta.setText(f"{self.size_text}  ·  {note}" if note else self.size_text)
        self._apply(PENDING)

    def set_running(self):
        self.status.setText("Đang xử lý")
        self.meta.setText(self.size_text)
        self.tracker.set_step(0)
        self.meter.start()
        self._apply(RUNNING)

    def set_step(self, index: int, detail: str):
        self.tracker.set_step(index, detail)

    def set_note(self, note: str):
        self.meta.setText(f"{self.size_text}  ·  {note}" if note else self.size_text)

    def set_done(self, result):
        self.result = result
        language = LANGUAGE_NAMES.get(result.language, result.language)
        minutes, seconds = divmod(int(result.duration), 60)
        took = f"  ·  xử lý {span_text(result.elapsed)}" if result.elapsed else ""
        self.meta.setText(f"{self.size_text}  ·  {minutes}:{seconds:02d}  ·  {language}{took}  ·  {result.output.name}")
        self.status.setText("Đã chuyển thành công")
        self.status.setToolTip(f"Tệp {self.path.name} đã được chuyển thành công sang văn bản.")
        self._apply(DONE)

    def set_error(self, message: str):
        self.error = message
        self.tracker.fail()
        self.meta.setText(f"{self.size_text}  ·  {message}")
        self.status.setText("Lỗi")
        self.setToolTip(message)
        self.status.setToolTip(message)
        self._apply(ERROR)

    def set_retry(self):
        self.setToolTip("")
        self.set_pending()


class FolderGroup(QWidget):
    """Thư mục nhiều tệp: một hàng tóm tắt, mở rộng để xem chi tiết."""
    remove_requested = Signal(object)

    def __init__(self, folder, parent=None):
        super().__init__(parent)
        self.folder = Path(folder)
        self.cards = []
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.header = SoftCard()
        row = QHBoxLayout(self.header)
        row.setContentsMargins(18, 14, 16, 18)
        row.setSpacing(12)
        row.addWidget(icon_tile("folder"))
        info = QVBoxLayout()
        info.setSpacing(1)
        self.title = ElidedLabel("")
        self.title.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.title.setToolTip(str(self.folder))
        self.summary = ElidedLabel("")
        self.summary.setProperty("role", "caption")
        info.addWidget(self.title)
        info.addWidget(self.summary)
        row.addLayout(info, 1)
        self.toggle = button("Xem chi tiết", self.flip, "", "chevron")
        row.addWidget(self.toggle)
        self.remove = tool_button("close", "Xóa cả thư mục khỏi hàng đợi", lambda: self.remove_requested.emit(self))
        row.addWidget(self.remove)
        column.addWidget(self.header)
        self.body = QWidget()
        self.body_layout = QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(28, 0, 0, 0)
        self.body_layout.setSpacing(2)
        self.body.hide()
        column.addWidget(self.body)

    def add(self, card):
        self.cards.append(card)
        self.body_layout.addWidget(card)
        self.refresh()

    def discard(self, card):
        if card in self.cards:
            self.cards.remove(card)
            self.refresh()

    def flip(self):
        self.set_expanded(not self.body.isVisibleTo(self))

    def set_expanded(self, value: bool):
        self.body.setVisible(value)
        self.toggle.setText("Thu gọn" if value else "Xem chi tiết")
        self.toggle.setIcon(icons.icon("chevron-up" if value else "chevron", theme.MUTED, 16))

    def refresh(self):
        total = len(self.cards)
        done = sum(c.state == DONE for c in self.cards)
        failed = sum(c.state == ERROR for c in self.cards)
        running = next((c for c in self.cards if c.state == RUNNING), None)
        self.title.setText(f"Đã tải: {total} tệp từ thư mục: {self.folder.name or self.folder}")
        parts = []
        if done or failed or running:
            parts.append(f"Xong {done}/{total}")
        else:
            parts.append("Đang chờ")
        if failed:
            parts.append(f"{failed} lỗi")
        if running:
            parts.append(f"Đang xử lý: {running.path.name}")
        self.summary.setText("  ·  ".join(parts))
        self.header.edge = theme.ACCENT if running else (theme.ERR if failed else theme.HOVER)
        self.header.update()

    def set_locked(self, locked: bool):
        self.remove.setEnabled(not locked)
