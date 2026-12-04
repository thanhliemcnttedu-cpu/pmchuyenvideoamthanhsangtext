"""Thanh tiêu đề, thanh điều khiển phía dưới và thanh tổng kết."""
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QToolButton, QVBoxLayout, QWidget)

from ..config import DEFAULT_MODEL, FORMATS, LANGUAGES, MODELS
from ..exporter import DEFAULT_HEADING
from ..engine import Options, default_model, model_ready, ram_warning
from . import icons, theme
from .widgets import button, label, tool_button


class TitleBar(QFrame):
    about = Signal()

    def __init__(self, window):
        super().__init__(window)
        self.window_ = window
        self.setObjectName("titleBar")
        self.setFixedHeight(46)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 0, 6, 0)
        row.setSpacing(2)
        left = QWidget()
        left_row = QHBoxLayout(left)
        left_row.setContentsMargins(0, 0, 0, 0)
        logo = tool_button("info", "Giới thiệu & hướng dẫn", self.about.emit, size=28)
        logo.setIcon(QIcon(icons.render(icons.logo_svg(), 28)))
        logo.setFocusPolicy(Qt.NoFocus)
        left_row.addWidget(logo)
        left_row.addStretch(1)
        right = QWidget()
        right_row = QHBoxLayout(right)
        right_row.setContentsMargins(0, 0, 0, 0)
        right_row.setSpacing(2)
        right_row.addStretch(1)
        right_row.addWidget(tool_button("minimize", "Thu nhỏ", window.showMinimized, size=16))
        self.max_button = tool_button("maximize", "Phóng to", self.toggle_max, size=16)
        right_row.addWidget(self.max_button)
        right_row.addWidget(tool_button("close", "Đóng", window.close, size=16))
        for b in right.findChildren(QToolButton):
            b.setFocusPolicy(Qt.NoFocus)
        # hai bên cùng bề rộng để tiêu đề nằm đúng giữa
        left.setFixedWidth(120)
        right.setFixedWidth(120)
        row.addWidget(left)
        title = label("AI Transcribe Desktop", "title")
        title.setAlignment(Qt.AlignCenter)
        title.setAttribute(Qt.WA_TransparentForMouseEvents)
        row.addWidget(title, 1)
        row.addWidget(right)

    def toggle_max(self):
        self.window_.showNormal() if self.window_.isMaximized() else self.window_.showMaximized()

    def sync(self):
        maximized = self.window_.isMaximized()
        self.max_button.setIcon(icons.icon("restore" if maximized else "maximize", theme.MUTED, 16))
        self.max_button.setToolTip("Khôi phục" if maximized else "Phóng to")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.window_.windowHandle():
            self.window_.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.toggle_max()


class ControlPanel(QFrame):
    start = Signal()
    stop = Signal()
    settings_requested = Signal()
    add_files = Signal()
    add_folder = Signal()
    record = Signal()

    def __init__(self, settings: QSettings, parent=None):
        super().__init__(parent)
        self.setObjectName("controlPanel")
        self.settings = settings
        self.running = False
        self.has_pending = False

        column = QVBoxLayout(self)
        column.setContentsMargins(20, 12, 20, 14)
        column.setSpacing(10)
        top = QHBoxLayout()
        top.setSpacing(16)
        column.addLayout(top)

        self.model = QComboBox()
        for name, title, ram, _size, _note in MODELS:
            self.model.addItem(f"{title}  ·  RAM {ram} GB", name)
        self.model.setFixedWidth(190)
        top.addLayout(self._field("Chọn mô hình", self.model))

        self.language = QComboBox()
        for key, title, _code, _prompt in LANGUAGES:
            self.language.addItem(title, key)
        self.language.setFixedWidth(200)
        top.addLayout(self._field("Ngôn ngữ", self.language))

        segment = QFrame()
        segment.setObjectName("segment")
        segment_row = QHBoxLayout(segment)
        segment_row.setContentsMargins(3, 3, 3, 3)
        segment_row.setSpacing(2)
        self.formats = QButtonGroup(self)
        for fmt in FORMATS:
            b = button(f".{fmt}")
            b.setCheckable(True)
            b.setProperty("fmt", fmt)
            self.formats.addButton(b)
            segment_row.addWidget(b)
        top.addLayout(self._field("Xuất thành", segment))

        folder_row = QHBoxLayout()
        folder_row.setSpacing(6)
        self.folder = QLineEdit()
        self.folder.setReadOnly(True)
        self.folder.setPlaceholderText("Cùng thư mục với tệp gốc")
        self.folder.setMinimumWidth(110)
        self.folder_change = button("Đổi...", self.pick_folder)
        self.folder_reset = tool_button("retry", "Về mặc định: lưu cùng thư mục tệp gốc", self.reset_folder, size=16)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(self.folder_change)
        folder_row.addWidget(self.folder_reset)
        holder = QWidget()
        holder.setLayout(folder_row)
        folder_row.setContentsMargins(0, 0, 0, 0)
        top.addLayout(self._field("Lưu tại", holder), 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(6)
        column.addLayout(bottom)
        self.add_file_button = tool_button("file-add", "Chọn tệp... (Ctrl+O)", self.add_files.emit)
        self.add_folder_button = tool_button("folders", "Chọn thư mục... (Ctrl+Shift+O)", self.add_folder.emit)
        bottom.addWidget(self.add_file_button)
        bottom.addWidget(self.add_folder_button)
        self.record_button = tool_button("mic", "Thu âm trực tiếp (Ctrl+R)", self.record.emit)
        bottom.addWidget(self.record_button)
        bottom.addWidget(tool_button("gear", "Cài đặt", self.settings_requested.emit))
        bottom.addSpacing(8)
        notes = QVBoxLayout()
        notes.setSpacing(2)
        self.auto_format = QCheckBox("Tự động định dạng văn bản")
        self.auto_format.setCursor(Qt.PointingHandCursor)
        self.note = QLabel()
        self.note.setProperty("role", "caption")
        self.note.setWordWrap(True)
        self.note.setMinimumWidth(100)
        notes.addWidget(self.auto_format)
        notes.addWidget(self.note)
        bottom.addLayout(notes, 1)
        self.start_button = button("BẮT ĐẦU CHUYỂN ĐỔI", self._main_clicked, "primary", "play")
        self.start_button.setObjectName("start")
        self.start_button.setMinimumWidth(250)
        bottom.addWidget(self.start_button)

        self._load()
        self.model.currentIndexChanged.connect(self._changed)
        self.language.currentIndexChanged.connect(self._changed)
        self.formats.buttonClicked.connect(self._changed)
        self.auto_format.toggled.connect(self._changed)
        self._changed()
        self.set_state(False, False)

    @staticmethod
    def _field(caption, widget):
        box = QVBoxLayout()
        box.setSpacing(4)
        box.addWidget(label(caption, "caption"))
        widget.setMinimumHeight(36)
        box.addWidget(widget)
        return box

    def _load(self):
        s = self.settings
        saved_model = s.value("model", "")
        # lần đầu chạy bản 1.2: chuyển người đang dùng mặc định cũ (Small) sang mô hình tốt hơn đã có sẵn
        if not saved_model or (str(s.value("schema", "1")) != "2" and saved_model == DEFAULT_MODEL):
            saved_model = default_model()
        s.setValue("schema", "2")
        self.model.setCurrentIndex(max(0, self.model.findData(saved_model)))
        self.language.setCurrentIndex(max(0, self.language.findData(s.value("language", "auto"))))
        fmt = s.value("format", "txt")
        for b in self.formats.buttons():
            b.setChecked(b.property("fmt") == (fmt if fmt in FORMATS else "txt"))
        saved = s.value("output_dir", "")
        self._set_folder(saved if saved and Path(saved).is_dir() else "")
        self.auto_format.setChecked(s.value("auto_format", True, type=bool))

    def _changed(self, *_):
        s = self.settings
        s.setValue("model", self.model.currentData())
        s.setValue("language", self.language.currentData())
        s.setValue("format", self.formats.checkedButton().property("fmt"))
        s.setValue("auto_format", self.auto_format.isChecked())
        self.update_note()

    def update_note(self):
        name = self.model.currentData()
        _, _, _, size, note = next(m for m in MODELS if m[0] == name)
        warning = ram_warning(name)
        if warning:
            text, color = warning, theme.ERR_TEXT
        else:
            ready = "đã có sẵn, chạy ngoại tuyến" if model_ready(name) else f"sẽ tải ~{size} MB ở lần đầu"
            text, color = f"{note} · {ready}", theme.MUTED
        self.note.setText(text)
        self.note.setStyleSheet(f"color: {color};")

    def _set_folder(self, path):
        self.folder.setText(path)
        self.folder.setToolTip(path or "Kết quả được lưu cùng thư mục với tệp gốc")
        self.folder.setCursorPosition(0)
        self.settings.setValue("output_dir", path)

    def pick_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu kết quả", self.folder.text())
        if path:
            self._set_folder(str(Path(path)))

    def reset_folder(self):
        self._set_folder("")

    def options(self) -> Options:
        return Options(
            model=self.model.currentData(),
            language=self.language.currentData(),
            fmt=self.formats.checkedButton().property("fmt"),
            output_dir=self.folder.text(),
            auto_format=self.auto_format.isChecked(),
            normalize=self.settings.value("normalize", False, type=bool),
            hotwords=self.settings.value("hotwords", ""),
            replacements=self.settings.value("replacements", ""),
            heading=self.settings.value("heading", DEFAULT_HEADING),
            show_source=self.settings.value("show_source", False, type=bool),
        )

    def _main_clicked(self):
        self.stop.emit() if self.running else self.start.emit()

    def set_state(self, running: bool, has_pending: bool, stopping: bool = False):
        """Khóa cấu hình khi đang chạy; nút chính đổi thành nút dừng."""
        self.running, self.has_pending = running, has_pending
        for w in (self.model, self.language, self.folder, self.folder_change, self.folder_reset,
                  self.auto_format, self.add_file_button, self.add_folder_button, self.record_button,
                  *self.formats.buttons()):
            w.setEnabled(not running)
        b = self.start_button
        if running:
            b.setText("ĐANG DỪNG..." if stopping else "DỪNG CHUYỂN ĐỔI")
            b.setProperty("kind", "danger")
            b.setIcon(icons.icon("stop", theme.CARD, 16))
            b.setEnabled(not stopping)
        else:
            b.setText("BẮT ĐẦU CHUYỂN ĐỔI")
            b.setProperty("kind", "primary")
            b.setIcon(icons.icon("play", theme.CARD, 16))
            b.setEnabled(has_pending)
        b.setCursor(Qt.PointingHandCursor if b.isEnabled() else Qt.ArrowCursor)
        b.style().unpolish(b)
        b.style().polish(b)
        if not running:
            self.update_note()


class CompletionBar(QFrame):
    copy_all = Signal()
    export_docx = Signal()
    open_folder = Signal()
    clear = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("completion")
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 10, 10)
        row.setSpacing(8)
        self.mark = QLabel()
        row.addWidget(self.mark)
        self.text = label("", wrap=True)
        self.text.setStyleSheet("font-size: 13px; font-weight: 500;")
        row.addWidget(self.text, 1)
        self.buttons = [button("Sao chép tất cả", self.copy_all.emit, "", "copy"),
                        button("Xuất .docx", self.export_docx.emit, "", "download"),
                        button("Mở thư mục", self.open_folder.emit, "", "folder")]
        for b in self.buttons:
            row.addWidget(b)
        self.new_button = button("Làm mới", self.clear.emit, "primary", "refresh")
        self.new_button.setToolTip("Xóa danh sách để chuyển tệp khác. Tệp đã lưu trên máy được giữ nguyên.")
        row.addWidget(self.new_button)
        row.addWidget(tool_button("close", "Ẩn", self.hide, size=14))
        self.hide()

    def present(self, message: str, error: bool, has_results: bool):
        self.setProperty("error", "true" if error else "false")
        self.style().unpolish(self)
        self.style().polish(self)
        self.mark.setPixmap(icons.pixmap("alert" if error else "check-circle",
                                         theme.ERR if error else theme.OK, 24, 2.0))
        self.text.setText(message)
        for b in self.buttons:
            b.setVisible(has_results)
        self.show()
