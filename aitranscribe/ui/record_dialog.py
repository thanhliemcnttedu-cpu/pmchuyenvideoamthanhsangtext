"""Hộp thoại thu âm trực tiếp: thu → dừng → nghe lại → xác nhận chuyển thành văn bản."""
import logging
import sys
from collections import deque
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRectF, QSettings, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox,
                               QSizePolicy, QVBoxLayout, QWidget)

from .. import exporter
from ..progress import clock_text
from ..recorder import DEFAULT_DEVICE, Recorder, RecordError, WinMicrophone, list_devices
from . import theme
from .widgets import button, label

log = logging.getLogger("aitranscribe")

IDLE, RECORDING, PAUSED, STOPPED = "idle", "recording", "paused", "stopped"
BARS = 72
QUIET = 0.08            # mức đỉnh thấp hơn thế này coi như micro không thu được gì


def default_folder() -> Path:
    documents = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
    return Path(documents or Path.home()) / "AI Transcribe" / "Ghi am"


class Waveform(QWidget):
    """Cột sóng âm chạy theo mức micro."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.levels = deque([0.0] * BARS, maxlen=BARS)
        self.live = False
        self.setFixedHeight(110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def push(self, level: float):
        self.levels.append(level)
        self.update()

    def clear(self):
        self.levels.extend([0.0] * BARS)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.CARD))
        p.drawRoundedRect(QRectF(self.rect()), 14, 14)
        step = (self.width() - 24) / BARS
        middle = self.height() / 2
        for i, level in enumerate(self.levels):
            height = max(3.0, level * (self.height() - 24))
            color = (theme.ACCENT if i % 2 else theme.TEAL) if self.live else theme.FAINT
            p.setBrush(QColor(color))
            p.drawRoundedRect(QRectF(12 + i * step, middle - height / 2, step * 0.62, height), 2, 2)


class RecordDialog(QDialog):
    def __init__(self, parent, settings: QSettings, source_factory=None):
        super().__init__(parent)
        self.settings = settings
        self.source_factory = source_factory or WinMicrophone
        self.recorder = None
        self.path = None          # có giá trị khi người dùng xác nhận chuyển đổi
        self.state = IDLE
        self.playing = False
        self.setWindowTitle("Thu âm trực tiếp")
        self.setMinimumWidth(660)

        column = QVBoxLayout(self)
        column.setContentsMargins(24, 20, 24, 20)
        column.setSpacing(12)
        column.addWidget(label("Thu âm trực tiếp từ micro", "h2"))

        device_row = QHBoxLayout()
        device_row.addWidget(label("Micro", "caption"))
        self.device = QComboBox()
        self.device.addItem("Micro mặc định của Windows", DEFAULT_DEVICE)
        for index, name in list_devices():
            self.device.addItem(name, index)
        self.device.setCurrentIndex(max(0, self.device.findText(settings.value("record_device", ""))))
        device_row.addWidget(self.device, 1)
        column.addLayout(device_row)

        self.time = QLabel("00:00")
        self.time.setAlignment(Qt.AlignCenter)
        self.time.setStyleSheet("font-size: 46px; font-weight: 700;")
        column.addWidget(self.time)
        self.wave = Waveform()
        column.addWidget(self.wave)
        self.status = label("", "muted", True)
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setMinimumHeight(48)
        column.addWidget(self.status)

        folder_row = QHBoxLayout()
        self.folder_label = label("", "caption", True)
        folder_row.addWidget(self.folder_label, 1)
        self.folder_button = button("Đổi thư mục...", self.pick_folder)
        self.folder_button.setAutoDefault(False)
        folder_row.addWidget(self.folder_button)
        column.addLayout(folder_row)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch(1)
        self.start_button = button("Bắt đầu thu âm", self.begin, "danger", "record")
        self.pause_button = button("Tạm dừng", self.toggle_pause, "", "pause")
        self.stop_button = button("Dừng thu âm", self.finish, "danger", "stop")
        self.play_button = button("Nghe lại", self.play, "", "speaker")
        self.again_button = button("Thu lại", self.again, "", "retry")
        self.confirm_button = button("Xác nhận && chuyển thành văn bản", self.confirm, "primary", "check")
        for b in (self.start_button, self.pause_button, self.stop_button, self.play_button,
                  self.again_button, self.confirm_button):
            b.setMinimumHeight(40)
            b.setAutoDefault(False)
            row.addWidget(b)
        row.addStretch(1)
        column.addLayout(row)

        self.timer = QTimer(self)
        self.timer.setInterval(80)
        self.timer.timeout.connect(self.tick)
        self.update_folder()
        self.set_state(IDLE)

    # ---- thư mục ----
    def folder(self) -> Path:
        return Path(self.settings.value("record_dir", "") or default_folder())

    def update_folder(self):
        self.folder_label.setText(f"Bản ghi được lưu tại: {self.folder()}")

    def pick_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu bản ghi", str(self.folder()))
        if path:
            self.settings.setValue("record_dir", str(Path(path)))
            self.update_folder()

    # ---- trạng thái ----
    def set_state(self, state: str, message: str = ""):
        self.state = state
        busy = state in (RECORDING, PAUSED)
        self.start_button.setVisible(state == IDLE)
        self.pause_button.setVisible(busy)
        self.pause_button.setText("Thu tiếp" if state == PAUSED else "Tạm dừng")
        self.stop_button.setVisible(busy)
        for b in (self.play_button, self.again_button, self.confirm_button):
            b.setVisible(state == STOPPED)
        self.play_button.setEnabled(sys.platform == "win32")
        self.device.setEnabled(state == IDLE)
        self.folder_button.setEnabled(state == IDLE)
        self.wave.live = state == RECORDING
        self.wave.update()
        defaults = {
            IDLE: "Nhấn \"Bắt đầu thu âm\". Thu bao lâu cũng được, đến khi bạn nhấn \"Dừng thu âm\".",
            RECORDING: "Đang thu âm... Hãy nói gần micro, rõ ràng.",
            PAUSED: "Đang tạm dừng. Âm thanh lúc này không được ghi.",
            STOPPED: "Đã dừng. Nghe lại, thu lại, hoặc xác nhận để chuyển thành văn bản.",
        }
        self.status.setStyleSheet(f"color: {theme.ERR_TEXT if message else theme.MUTED};")
        self.status.setText(message or defaults[state])

    def begin(self):
        if self.state != IDLE:
            return
        stamp = datetime.now().strftime("%Y-%m-%d %H-%M-%S")
        try:
            folder = self.folder()
            folder.mkdir(parents=True, exist_ok=True)
            target = exporter.unique_path(folder, f"Ghi am {stamp}", "wav")
            self.recorder = Recorder(target, self.source_factory(self.device.currentData()))
            self.recorder.start()
        except (RecordError, OSError) as exc:
            log.error("Không bắt đầu thu âm được: %s", exc)
            self.recorder = None
            self.set_state(IDLE, str(exc))
            return
        log.info("Bắt đầu thu âm (%s) vào %s", self.device.currentText(), self.recorder.path)
        self.settings.setValue("record_device", self.device.currentText())
        self.wave.clear()
        self.time.setText("00:00")
        self.set_state(RECORDING)
        self.timer.start()

    def tick(self):
        r = self.recorder
        if r is None or self.state not in (RECORDING, PAUSED):
            return
        self.time.setText(clock_text(r.seconds))
        if self.state == RECORDING:
            self.wave.push(r.level)
            if r.seconds > 4 and r.peak < QUIET:
                self.status.setStyleSheet(f"color: {theme.ERR_TEXT};")
                self.status.setText("Chưa nghe thấy âm thanh. Kiểm tra micro có bị tắt tiếng, chọn đúng micro, "
                                    "hoặc nói to hơn.")
            elif self.status.text().startswith("Chưa nghe"):
                self.set_state(RECORDING)
        if not r.active:      # luồng thu tự dừng vì lỗi
            self.finish()

    def toggle_pause(self):
        if self.state not in (RECORDING, PAUSED):
            return
        self.recorder.paused = self.state == RECORDING
        self.set_state(PAUSED if self.recorder.paused else RECORDING)

    def finish(self):
        if self.state not in (RECORDING, PAUSED):
            return
        self.timer.stop()
        r = self.recorder
        r.stop()
        self.time.setText(clock_text(r.seconds))
        log.info("Dừng thu âm: %.1f giây, mức đỉnh %.2f, lỗi: %s", r.seconds, r.peak, r.error or "không")
        if r.seconds < 0.5:
            r.discard()
            self.recorder = None
            self.set_state(IDLE, r.error or "Bản ghi quá ngắn, hãy thu lại.")
            return
        warning = r.error
        if not warning and r.peak < QUIET:
            warning = "Bản ghi gần như im lặng. Nên nghe lại hoặc thu lại trước khi chuyển đổi."
        self.set_state(STOPPED, warning)

    def play(self):
        if self.state == STOPPED and sys.platform == "win32":
            import winsound

            winsound.PlaySound(str(self.recorder.path), winsound.SND_FILENAME | winsound.SND_ASYNC)
            self.playing = True

    def stop_audio(self):
        if self.playing:
            import winsound

            winsound.PlaySound(None, 0)
            self.playing = False

    def ask_discard(self) -> str:
        """'keep' giữ tệp, 'delete' xóa tệp, '' quay lại."""
        box = QMessageBox(QMessageBox.Question, "Bản ghi chưa chuyển đổi",
                          f"Bạn muốn làm gì với bản ghi {self.recorder.path.name}?", parent=self)
        keep = box.addButton("Giữ tệp ghi âm", QMessageBox.AcceptRole)
        delete = box.addButton("Xóa bản ghi", QMessageBox.DestructiveRole)
        back = box.addButton("Quay lại", QMessageBox.RejectRole)
        box.setEscapeButton(back)
        box.exec()
        return {keep: "keep", delete: "delete"}.get(box.clickedButton(), "")

    def release(self) -> bool:
        """Xử lý bản ghi đang có trước khi bỏ nó. False nếu người dùng muốn quay lại."""
        self.stop_audio()
        if self.state in (RECORDING, PAUSED):
            self.finish()
        if self.recorder is None:
            return True
        choice = self.ask_discard()
        if not choice:
            return False
        if choice == "delete":
            try:
                self.recorder.discard()
            except OSError:
                log.exception("Không xóa được bản ghi")
        self.recorder = None
        return True

    def again(self):
        if self.release():
            self.time.setText("00:00")
            self.wave.clear()
            self.set_state(IDLE)

    def confirm(self):
        if self.state != STOPPED:
            return
        self.stop_audio()
        self.path = self.recorder.path
        self.recorder = None
        self.accept()

    def reject(self):
        if self.release():
            self.timer.stop()
            super().reject()
