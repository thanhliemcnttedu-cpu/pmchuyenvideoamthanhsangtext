"""Hộp thoại: xem trước & hiệu chỉnh, cài đặt, giới thiệu."""
import os

from PySide6.QtCore import QSettings, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget)

from .. import __version__, config, exporter
from ..config import data_dir
from . import icons, theme
from .review import ReviewBar
from .widgets import ToastManager, button, label


class PreviewDialog(QDialog):
    def __init__(self, window, card):
        super().__init__(window)
        self.window_, self.card = window, card
        result = card.result
        self.setWindowTitle(f"Xem trước & hiệu chỉnh - {result.source.name}")
        self.resize(min(760, window.width() - 80), min(600, window.height() - 40))
        column = QVBoxLayout(self)
        column.setContentsMargins(22, 18, 22, 18)
        column.setSpacing(10)
        column.addWidget(label(result.source.name, "h2", True))
        column.addWidget(label(f"Tệp kết quả: {result.output}", "caption", True))
        self.editor = QPlainTextEdit()
        self.editor.setPlainText(result.content)
        self.review = ReviewBar(self, window.settings, result)
        column.addWidget(self.review)
        column.addWidget(self.editor, 1)
        heading_row = QHBoxLayout()
        heading_row.addWidget(label("Tiêu đề trong tệp Word", "caption"))
        self.heading = QLineEdit(result.heading)
        self.heading.setPlaceholderText("Để trống nếu không cần tiêu đề")
        heading_row.addWidget(self.heading, 1)
        column.addLayout(heading_row)
        self.review.mark()
        self.finished.connect(lambda _code: self.review.stop_audio())
        row = QHBoxLayout()
        row.addWidget(button("Sao chép", self.copy, "", "copy"))
        row.addWidget(button("Tải xuống...", self.download, "", "download"))
        row.addStretch(1)
        row.addWidget(button("Đóng", self.reject))
        save = button("Lưu tệp", self.save, "primary")
        save.setMinimumWidth(110)
        row.addWidget(save)
        column.addLayout(row)
        self.toasts = ToastManager(self)
        QShortcut(QKeySequence.Save, self, self.save)

    def apply(self):
        """Ghi nội dung đang sửa vào kết quả trong bộ nhớ."""
        result = self.card.result
        result.heading = self.heading.text().strip()
        content = self.editor.toPlainText()
        if content == result.content:
            return
        result.content = content
        if result.fmt == "srt":
            result.text = exporter.srt_to_text(content)
        else:
            result.text = content

    def copy(self):
        text = self.editor.toPlainText()
        if self.card.result.fmt == "srt":
            text = exporter.srt_to_text(text)
        self.window_.copy_text(text, self.toasts)

    def download(self):
        self.apply()
        self.window_.download(self.card, self.toasts)

    def save(self):
        self.apply()
        result = self.card.result
        try:
            exporter.write_output(result.output, result.fmt, result.content, result.source.name,
                                  result.duration, result.heading, result.show_source)
        except OSError as exc:
            QMessageBox.warning(self, "Không lưu được",
                                f"Không ghi được tệp. Hãy đóng tệp nếu đang mở ở phần mềm khác.\n\n{exc}")
            return
        self.accept()
        self.window_.toasts.show(f"Đã lưu {result.output.name}.", "ok", 3000)

    def reject(self):
        if self.editor.toPlainText() != self.card.result.content:
            box = QMessageBox(QMessageBox.Question, "Chưa lưu", "Bỏ các chỉnh sửa chưa lưu?", parent=self)
            discard = box.addButton("Bỏ chỉnh sửa", QMessageBox.DestructiveRole)
            box.addButton("Tiếp tục sửa", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not discard:
                return
        super().reject()


class SettingsDialog(QDialog):
    def __init__(self, window, settings: QSettings, running: bool):
        super().__init__(window)
        self.settings = settings
        self.setWindowTitle("Cài đặt")
        self.setFixedWidth(520)
        column = QVBoxLayout(self)
        column.setContentsMargins(24, 20, 24, 20)
        column.setSpacing(10)
        column.addWidget(label("Cài đặt", "h2"))
        self.normalize = QCheckBox("Chuẩn hóa một số từ địa phương / viết tắt tiếng Việt")
        self.normalize.setChecked(settings.value("normalize", False, type=bool))
        self.normalize.setEnabled(not running)
        column.addWidget(self.normalize)
        column.addWidget(label("Ví dụ: \"hổng có\" thành \"không có\", \"bi chừ\" thành \"bây giờ\". "
                               "Chỉ áp dụng khi bật tự động định dạng.", "caption", True))
        column.addSpacing(8)
        column.addWidget(label("Tiêu đề mặc định của tệp Word", "title"))
        self.heading = QLineEdit(settings.value("heading", exporter.DEFAULT_HEADING))
        self.heading.setPlaceholderText("Để trống nếu không cần tiêu đề")
        column.addWidget(self.heading)
        self.show_source = QCheckBox("Ghi tên tệp nguồn và thời lượng dưới tiêu đề")
        self.show_source.setChecked(settings.value("show_source", False, type=bool))
        column.addWidget(self.show_source)
        self.heading.setEnabled(not running)
        self.show_source.setEnabled(not running)
        column.addSpacing(8)
        column.addWidget(label("Tên riêng, thuật ngữ thường gặp (cách nhau bằng dấu phẩy)", "title"))
        self.hotwords = QLineEdit(settings.value("hotwords", ""))
        self.hotwords.setPlaceholderText("Ví dụ: Đồng Văn, Quản Bạ, người Mông")
        column.addWidget(self.hotwords)
        column.addWidget(label("Mô hình được gợi ý trước để dễ nghe đúng các từ này. Nên nhập ngắn gọn, "
                               "đúng chủ đề của tệp.", "caption", True))
        column.addSpacing(8)
        column.addWidget(label("Từ điển sửa lỗi (mỗi dòng: từ sai = từ đúng)", "title"))
        self.replacements = QPlainTextEdit(settings.value("replacements", ""))
        self.replacements.setPlaceholderText("duyên ráng = duyên dáng\nquản bạ = Quản Bạ")
        self.replacements.setFixedHeight(110)
        column.addWidget(self.replacements)
        column.addWidget(label("Tự động thay trong mọi kết quả về sau.", "caption", True))
        self.hotwords.setEnabled(not running)
        self.replacements.setEnabled(not running)
        column.addSpacing(8)
        column.addWidget(label("Mô hình AI và nhật ký lỗi được lưu tại:", "caption"))
        path = label(str(data_dir()), wrap=True)
        path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        column.addWidget(path)
        open_row = QHBoxLayout()
        open_row.addWidget(button("Mở thư mục dữ liệu",
                                  lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir()))),
                                  "", "folder"))
        open_row.addStretch(1)
        column.addLayout(open_row)
        column.addSpacing(10)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(button("Hủy bỏ", self.reject))
        row.addWidget(button("Lưu", self.accept, "primary"))
        column.addLayout(row)

    def accept(self):
        self.settings.setValue("normalize", self.normalize.isChecked())
        self.settings.setValue("heading", self.heading.text().strip())
        self.settings.setValue("show_source", self.show_source.isChecked())
        self.settings.setValue("hotwords", self.hotwords.text().strip())
        self.settings.setValue("replacements", self.replacements.toPlainText().strip())
        super().accept()


class AboutDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.setWindowTitle("Thông tin về Phần mềm & Tác giả")
        self.resize(520, min(560, window.height() - 40))
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 14)
        area = QScrollArea()
        area.setWidgetResizable(True)
        body = QWidget()
        body.setObjectName("queueHost")
        area.setWidget(body)
        outer.addWidget(area, 1)
        column = QVBoxLayout(body)
        column.setContentsMargins(24, 20, 24, 10)
        column.setSpacing(6)
        title = label("Thông tin về Phần mềm & Tác giả", "h2", True)
        title.setAlignment(Qt.AlignCenter)
        column.addWidget(title)
        head = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icons.render(icons.logo_svg(), 64))
        head.addWidget(logo)
        head.addWidget(label(f"AI Transcribe Desktop v{__version__}", "title", True), 1)
        column.addLayout(head)

        def section(name, text):
            column.addSpacing(10)
            column.addWidget(label(name, "title"))
            w = label(text, "muted", True)
            w.setTextInteractionFlags(Qt.TextSelectableByMouse)
            column.addWidget(w)

        section("Chủ trì dự án & Đơn vị yêu cầu",
                f"{config.OWNER}\nQuản lý dự án, định hướng sản phẩm, kiểm thử chất lượng (QA/QC)")
        section("Đội ngũ Phát triển Kỹ thuật",
                f"Claude PC AI (Anthropic)\nKiến trúc sư phần mềm, lập trình viên chính, "
                f"dưới sự chỉ đạo của {config.OWNER}")
        section("Hướng dẫn nhanh",
                "1. Kéo thả tệp hoặc cả thư mục âm thanh/video vào cửa sổ.\n"
                "2. Chọn mô hình, ngôn ngữ, định dạng và nơi lưu.\n"
                "3. Nhấn \"BẮT ĐẦU CHUYỂN ĐỔI\".\n"
                "Hoặc nhấn \"Thu âm trực tiếp\", thu xong thì xác nhận để chuyển thành văn bản.\n"
                "4. Dùng các nút trên thẻ tệp để sao chép, xem trước, tải xuống hoặc mở thư mục.")
        section("Quyền riêng tư",
                "Âm thanh, video và văn bản được xử lý hoàn toàn trên máy này. Internet chỉ cần cho "
                "lần đầu tải mỗi mô hình AI.")
        contacts = [f"{n}: {v}" for n, v in (
            ("Email", config.CONTACT_EMAIL), ("Điện thoại", config.CONTACT_PHONE),
            ("Website/GitHub", config.CONTACT_WEBSITE))]
        section("Bản quyền & Liên hệ", "\n".join([f"© 2024–2026 {config.OWNER}", *contacts]))
        section("Mã nguồn mở sử dụng",
                "OpenAI Whisper, faster-whisper, CTranslate2, FFmpeg (PyAV), Silero VAD, "
                "Qt for Python (PySide6), python-docx, phông Be Vietnam Pro (OFL).")
        column.addStretch(1)
        row = QHBoxLayout()
        row.setContentsMargins(24, 0, 24, 0)
        row.addStretch(1)
        row.addWidget(button("Đóng", self.accept, "primary"))
        outer.addLayout(row)
