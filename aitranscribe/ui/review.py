"""Rà lỗi trong hộp xem trước: tô vàng từ mô hình không chắc, nghe lại đúng đoạn đó, ghi nhớ cách sửa."""
import logging
import sys
import wave

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QApplication, QHBoxLayout, QInputDialog, QMessageBox, QTextEdit, QWidget

from .. import formatter
from ..config import data_dir
from .widgets import button, label

log = logging.getLogger("aitranscribe")

DOUBT = 0.5          # dưới độ tin cậy này thì đánh dấu cần kiểm tra
MARK = "#FFE066"


def cut_audio(source, start: float, end: float, target):
    """Ghi đoạn [start, end] giây của tệp gốc ra WAV để phát lại."""
    from .. import engine  # noqa: F401  (nạp thư viện C++ trước)
    from faster_whisper.audio import decode_audio

    audio = decode_audio(str(source), sampling_rate=16000)
    piece = audio[int(max(0.0, start) * 16000):int(end * 16000)]
    with wave.open(str(target), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes((piece.clip(-1, 1) * 32767).astype("<i2").tobytes())


class ReviewBar(QWidget):
    def __init__(self, dialog, settings: QSettings, result):
        super().__init__(dialog)
        self.dialog, self.settings, self.result = dialog, settings, result
        self.words = []      # [(con trỏ trong văn bản, bắt đầu, kết thúc, độ tin cậy)]
        self.index = -1
        self.playing = False
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)
        self.info = label("", "caption", True)
        row.addWidget(self.info, 1)
        self.next_button = button("Từ nghi ngờ tiếp", self.next_doubt, "", "chevron")
        self.play_button = button("Nghe đoạn này", self.play, "", "speaker")
        self.fix_button = button("Sửa && ghi nhớ...", self.fix, "", "doc-pen")
        self.play_button.setToolTip("Phát lại âm thanh quanh vị trí con trỏ")
        self.fix_button.setToolTip("Sửa từ đang chọn ở mọi chỗ và tự sửa trong các lần sau")
        for b in (self.next_button, self.play_button, self.fix_button):
            b.setAutoDefault(False)
            row.addWidget(b)

    def mark(self):
        editor = self.dialog.editor
        self.words, self.index = [], -1
        for i, j, start, end, probability in formatter.locate_words(editor.toPlainText(), self.result.words):
            cursor = QTextCursor(editor.document())
            cursor.setPosition(i)
            cursor.setPosition(j, QTextCursor.KeepAnchor)
            self.words.append((cursor, start, end, probability))
        style = QTextCharFormat()
        style.setBackground(QColor(MARK))
        selections = []
        for cursor, *_ in self.doubts():
            selection = QTextEdit.ExtraSelection()
            selection.cursor, selection.format = cursor, style
            selections.append(selection)
        editor.setExtraSelections(selections)
        count = len(selections)
        self.info.setText(f"{count} từ tô vàng là chỗ máy nghe chưa chắc." if count
                          else "Không có từ nào bị đánh dấu nghi ngờ.")
        self.next_button.setEnabled(count > 0)
        self.play_button.setEnabled(bool(self.words) and sys.platform == "win32")

    def doubts(self):
        return [w for w in self.words if w[3] < DOUBT and w[0].hasSelection()]

    def next_doubt(self):
        doubts = self.doubts()
        if not doubts:
            return
        self.index = (self.index + 1) % len(doubts)
        self.dialog.editor.setTextCursor(QTextCursor(doubts[self.index][0]))
        self.dialog.editor.ensureCursorVisible()
        self.dialog.editor.setFocus()

    def span_at_cursor(self):
        """Khoảng thời gian (giây) quanh từ gần con trỏ nhất."""
        if not self.words:
            return None
        position = self.dialog.editor.textCursor().position()
        _, start, end, _ = min(self.words, key=lambda w: abs(w[0].position() - position))
        return max(0.0, start - 2.0), end + 2.5

    def play(self):
        span = self.span_at_cursor()
        if not span or sys.platform != "win32":
            return
        import winsound

        self.stop_audio()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            folder = data_dir() / "tmp"
            folder.mkdir(exist_ok=True)
            target = folder / "doan-nghe-lai.wav"
            cut_audio(self.result.source, *span, target)
            winsound.PlaySound(str(target), winsound.SND_FILENAME | winsound.SND_ASYNC)
            self.playing = True
        except Exception:
            log.exception("Không phát lại được âm thanh")
            self.info.setText("Không phát lại được: tệp gốc đã bị di chuyển hoặc thiết bị âm thanh lỗi.")
        finally:
            QApplication.restoreOverrideCursor()

    def stop_audio(self):
        if self.playing:
            import winsound

            winsound.PlaySound(None, 0)
            self.playing = False

    def fix(self):
        cursor = self.dialog.editor.textCursor()
        if not cursor.hasSelection():
            cursor.select(QTextCursor.WordUnderCursor)
        wrong = cursor.selectedText().strip()
        if not wrong or " " in wrong or "=" in wrong:
            QMessageBox.information(self.dialog, "Sửa & ghi nhớ", "Hãy bôi đen từ hoặc cụm từ bị sai trước.")
            return
        right, accepted = QInputDialog.getText(self.dialog, "Sửa & ghi nhớ", f"Thay \"{wrong}\" bằng:",
                                               text=wrong)
        if accepted and right.strip() and right.strip() != wrong:
            self.apply_fix(wrong, right.strip())

    def apply_fix(self, wrong: str, right: str):
        editor = self.dialog.editor
        replaced = formatter.apply_replacements(editor.toPlainText(), [(wrong, right)])
        if replaced != editor.toPlainText():
            whole = QTextCursor(editor.document())
            whole.select(QTextCursor.Document)
            whole.insertText(replaced)    # vẫn hoàn tác được bằng Ctrl+Z
            self.mark()
        saved = [line for line in self.settings.value("replacements", "").splitlines()
                 if line.partition("=")[0].strip().lower() != wrong.lower()]
        self.settings.setValue("replacements", "\n".join(saved + [f"{wrong} = {right}"]).strip())
        self.info.setText(f"Đã sửa và ghi nhớ: {wrong} → {right}")
