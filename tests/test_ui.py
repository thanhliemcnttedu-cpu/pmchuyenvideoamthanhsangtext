"""Kiểm thử giao diện không cần màn hình: thông báo nổi, làm mới danh sách."""
import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton, QWidget

from aitranscribe.ui.main_window import MainWindow
from aitranscribe.ui.widgets import ToastManager

app = QApplication.instance() or QApplication([])


class ToastTests(unittest.TestCase):
    def setUp(self):
        self.host = QWidget()
        self.host.resize(800, 600)
        self.host.show()
        self.toasts = ToastManager(self.host)   # chủ không có thuộc tính "toasts" như cửa sổ chính

    def test_toast_disappears_after_its_duration(self):
        self.toasts.show("Đang bắt đầu...", "busy", 50)
        QTest.qWait(250)
        self.assertEqual(self.toasts.items, [])

    def test_close_button_works(self):
        toast = self.toasts.show("Xong", "ok", 60000)
        toast.findChildren(QToolButton)[-1].click()
        self.assertEqual(self.toasts.items, [])


class RefreshTests(unittest.TestCase):
    def test_clear_all_empties_list_and_keeps_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(14):
                (Path(tmp) / f"{i}.mp3").write_bytes(b"x")
            single = Path(tmp) / "rieng.wav"
            single.write_bytes(b"x")
            settings = QSettings(str(Path(tmp) / "s.ini"), QSettings.IniFormat)
            window = MainWindow(settings=settings)
            window.add_paths([tmp])
            self.assertEqual(len(window.cards), 15)
            window.clear_all()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertEqual((window.cards, window.groups, window.stack.currentIndex()), ({}, [], 0))
            self.assertTrue(single.exists())
            self.assertEqual(window.add_paths([single]), 1)
            window.close()


if __name__ == "__main__":
    unittest.main()
