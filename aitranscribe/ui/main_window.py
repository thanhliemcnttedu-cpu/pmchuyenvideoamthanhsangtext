"""Cửa sổ chính (Single Window App)."""
import logging
import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtCore import QEvent, QSettings, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QMainWindow, QMessageBox,
                               QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from .. import exporter
from .. import APP_NAME
from ..config import MEDIA_EXTS
from ..engine import Transcriber, model_ready, ram_warning
from ..media import is_media, path_key, scan_folder
from ..progress import span_text
from ..worker import Worker
from . import icons, theme
from .cards import DONE, ERROR, PENDING, RUNNING, FileCard, FolderGroup
from .dialogs import AboutDialog, PreviewDialog, SettingsDialog
from .panels import CompletionBar, ControlPanel, TitleBar
from .record_dialog import RecordDialog
from .widgets import DropZone, GlobalProgress, ToastManager, button, label

log = logging.getLogger("aitranscribe")

GROUP_THRESHOLD = 10     # thư mục nhiều hơn số này được gộp thành một hàng tóm tắt
EDGE = 6                 # bề rộng vùng kéo giãn cửa sổ


def short_name(name: str, limit: int = 40) -> str:
    return name if len(name) <= limit else name[:limit - 15] + "…" + name[-14:]


def open_folder(path: Path):
    """Mở thư mục; trên Windows/macOS chọn sẵn tệp kết quả."""
    path = Path(path)
    try:
        if path.is_file() and sys.platform == "win32":
            subprocess.Popen(f'explorer /select,"{path}"')
            return
        if path.is_file() and sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(path)])
            return
    except OSError:
        log.exception("Không mở được trình quản lý tệp")
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path.parent if path.is_file() else path)))


class MainWindow(QMainWindow):
    def __init__(self, settings: QSettings = None, transcriber=None):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(icons.app_icon())
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowMinMaxButtonsHint)
        self.setMinimumSize(900, 620)
        self.resize(1100, 740)
        self.setAcceptDrops(True)
        self.settings = settings or QSettings("AITranscribe", "AITranscribeDesktop")
        self.transcriber = transcriber or Transcriber()
        self.cards = {}      # khóa đường dẫn -> FileCard
        self.groups = []
        self.worker = None
        self.batch = []      # thẻ thuộc lượt chạy gần nhất
        self.busy_toast = None
        self.current = None  # khóa tệp đang xử lý
        self.preview_after = None   # khóa tệp cần mở xem trước khi xong (sau thu âm)
        self.batch_started = 0.0
        self.clock = QTimer(self)
        self.clock.setInterval(100)
        self.clock.timeout.connect(self.update_progress)
        self._resizing_cursor = False

        root = QWidget()
        root.setObjectName("root")
        root.setStyleSheet(f"#root {{ background: {theme.BG}; border: 1px solid {theme.BORDER}; }}")
        root.setAttribute(Qt.WA_StyledBackground)
        self.setCentralWidget(root)
        column = QVBoxLayout(root)
        column.setContentsMargins(1, 1, 1, 1)
        column.setSpacing(0)

        self.title_bar = TitleBar(self)
        self.title_bar.about.connect(lambda: AboutDialog(self).exec())
        column.addWidget(self.title_bar)
        self.progress = GlobalProgress()
        self.progress.hide()
        column.addWidget(self.progress)

        self.content = QWidget()
        content_layout = QVBoxLayout(self.content)
        content_layout.setContentsMargins(20, 10, 20, 10)
        content_layout.setSpacing(8)
        self.stack = QStackedWidget()
        content_layout.addWidget(self.stack, 1)

        empty = QWidget()
        empty_layout = QVBoxLayout(empty)
        empty_layout.setContentsMargins(60, 20, 60, 20)
        self.big_drop = DropZone(compact=False)
        self.big_drop.setMaximumHeight(430)
        empty_layout.addWidget(self.big_drop)
        self.stack.addWidget(empty)

        queue = QWidget()
        queue_layout = QVBoxLayout(queue)
        queue_layout.setContentsMargins(0, 0, 0, 0)
        queue_layout.setSpacing(6)
        self.small_drop = DropZone(compact=True)
        queue_layout.addWidget(self.small_drop)
        self.count = label("", "caption")
        header = QHBoxLayout()
        header.addWidget(self.count, 1)
        self.clear_done_button = button("Xóa tệp đã xong", self.clear_finished, "link", "check")
        self.clear_button = button("Làm mới danh sách", self.clear_all, "link", "refresh")
        self.clear_button.setToolTip("Xóa danh sách (Ctrl+N). Tệp trên máy được giữ nguyên.")
        header.addWidget(self.clear_done_button)
        header.addWidget(self.clear_button)
        queue_layout.addLayout(header)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.viewport().setStyleSheet("background: transparent;")
        host = QWidget()
        host.setObjectName("queueHost")
        self.list_layout = QVBoxLayout(host)
        self.list_layout.setContentsMargins(0, 0, 4, 0)
        self.list_layout.setSpacing(2)
        self.list_layout.addStretch(1)
        self.scroll.setWidget(host)
        queue_layout.addWidget(self.scroll, 1)
        self.stack.addWidget(queue)

        self.completion = CompletionBar()
        self.completion.copy_all.connect(self.copy_all)
        self.completion.export_docx.connect(self.export_all_docx)
        self.completion.open_folder.connect(self.open_batch_folder)
        self.completion.clear.connect(self.clear_all)
        content_layout.addWidget(self.completion)
        column.addWidget(self.content, 1)

        self.panel = ControlPanel(self.settings)
        self.panel.start.connect(self.start)
        self.panel.stop.connect(self.stop)
        self.panel.add_files.connect(self.pick_files)
        self.panel.add_folder.connect(self.pick_folder)
        self.panel.settings_requested.connect(self.show_settings)
        self.panel.record.connect(self.record)
        column.addWidget(self.panel)

        for zone in (self.big_drop, self.small_drop):
            zone.choose_files.connect(self.pick_files)
            zone.choose_folder.connect(self.pick_folder)
            zone.record.connect(self.record)
        self.toasts = ToastManager(self.stack)
        QShortcut(QKeySequence("Ctrl+O"), self, self.pick_files)
        QShortcut(QKeySequence("Ctrl+Shift+O"), self, self.pick_folder)
        QShortcut(QKeySequence("Ctrl+Return"), self, self.start)
        QShortcut(QKeySequence("Ctrl+R"), self, self.record)
        QShortcut(QKeySequence("Ctrl+N"), self, self.clear_all)
        QApplication.instance().installEventFilter(self)
        self.refresh()

    # ------------------------------------------------------------ nhập liệu
    @property
    def running(self) -> bool:
        return self.worker is not None

    def pick_files(self):
        if self.running:
            return
        patterns = " ".join(f"*{e}" for e in sorted(MEDIA_EXTS))
        files, _ = QFileDialog.getOpenFileNames(
            self, "Chọn tệp âm thanh hoặc video", self.settings.value("last_dir", ""),
            f"Âm thanh/Video ({patterns});;Tất cả tệp (*)")
        if files:
            self.settings.setValue("last_dir", str(Path(files[0]).parent))
            self.add_paths(files)

    def pick_folder(self):
        if self.running:
            return
        folder = QFileDialog.getExistingDirectory(self, "Chọn thư mục", self.settings.value("last_dir", ""))
        if folder:
            self.settings.setValue("last_dir", folder)
            self.add_paths([folder])

    def add_paths(self, paths):
        """Thêm tệp/thư mục: lọc định dạng, quét đệ quy, loại trùng."""
        if self.running:
            self.toasts.show("Đang chuyển đổi, hãy đợi xong rồi thêm tệp.", "info")
            return 0
        added = unsupported = duplicate = 0
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for raw in paths:
                p = Path(raw)
                if p.is_dir():
                    found = scan_folder(p)
                    fresh = [f for f in found if path_key(f) not in self.cards]
                    duplicate += len(found) - len(fresh)
                    if not found:
                        self.toasts.show(f"Không có tệp âm thanh/video trong thư mục: {p.name}", "info")
                        continue
                    group = None
                    if len(fresh) > GROUP_THRESHOLD:
                        group = FolderGroup(p)
                        group.remove_requested.connect(self.remove_group)
                        self.groups.append(group)
                        self._insert(group)
                    for f in fresh:
                        added += self._add_card(f, group)
                elif p.is_file() and is_media(p):
                    if path_key(p) in self.cards:
                        duplicate += 1
                    else:
                        added += self._add_card(p, None)
                else:
                    unsupported += 1
        finally:
            QApplication.restoreOverrideCursor()
        if added:
            self.completion.hide()
            self.progress.hide()
        notes = []
        if unsupported:
            notes.append(f"{unsupported} tệp không được hỗ trợ")
        if duplicate:
            notes.append(f"{duplicate} tệp đã có trong hàng đợi")
        if notes:
            self.toasts.show("Đã bỏ qua " + " và ".join(notes) + ".", "info")
        self.refresh()
        return added

    def _insert(self, widget):
        self.list_layout.insertWidget(self.list_layout.count() - 1, widget)

    def _add_card(self, path, group) -> int:
        card = FileCard(path)
        if card.key in self.cards:
            card.deleteLater()
            return 0
        card.group = group
        card.action.connect(self.card_action)
        self.cards[card.key] = card
        if group:
            group.add(card)
        else:
            self._insert(card)
        return 1

    def remove_card(self, card):
        if card.state == RUNNING or self.running:
            return
        self.cards.pop(card.key, None)
        if card in self.batch:
            self.batch.remove(card)
        group = card.group
        card.hide()
        card.setParent(None)
        card.deleteLater()
        if group:
            group.discard(card)
            if not group.cards:
                self.remove_group(group)
        if not self.cards:
            self.completion.hide()
            self.progress.hide()
        self.refresh()

    def remove_group(self, group):
        if self.running or group not in self.groups:
            return
        self.groups.remove(group)
        for card in list(group.cards):
            self.cards.pop(card.key, None)
            if card in self.batch:
                self.batch.remove(card)
        group.hide()
        group.setParent(None)
        group.deleteLater()
        if not self.cards:
            self.completion.hide()
            self.progress.hide()
        self.refresh()

    def clear_finished(self):
        if self.running:
            return
        for card in [c for c in self.cards.values() if c.state == DONE]:
            self.remove_card(card)
        self.completion.hide()
        self.progress.hide()

    def clear_all(self):
        """Làm mới: bỏ mọi tệp khỏi danh sách. Không xóa gì trên đĩa."""
        if self.running:
            return
        for group in list(self.groups):
            self.remove_group(group)
        for card in list(self.cards.values()):
            self.remove_card(card)
        self.batch, self.preview_after = [], None
        for toast in list(self.toasts.items):
            self.toasts.remove(toast)
        self.completion.hide()
        self.progress.hide()
        self.refresh()

    def record(self):
        """Thu âm từ micro, xác nhận rồi chuyển ngay thành văn bản."""
        if self.running:
            self.toasts.show("Đang chuyển đổi, hãy đợi xong rồi thu âm.", "info")
            return
        dialog = RecordDialog(self, self.settings)
        if dialog.exec() and dialog.path:
            self.process_recording(dialog.path)

    def process_recording(self, path):
        self.add_paths([path])
        card = self.cards.get(path_key(path))
        if card:
            self.preview_after = card.key
            self.start([card])
            if not self.running:
                self.preview_after = None

    def ordered_cards(self):
        return list(self.cards.values())

    def refresh(self):
        self.stack.setCurrentIndex(1 if self.cards else 0)
        pending = sum(c.state == PENDING for c in self.cards.values())
        done = sum(c.state == DONE for c in self.cards.values())
        failed = sum(c.state == ERROR for c in self.cards.values())
        text = f"Hàng đợi: {len(self.cards)} tệp  ·  {pending} đang chờ"
        if done:
            text += f"  ·  {done} đã xong"
        if failed:
            text += f"  ·  {failed} lỗi"
        self.count.setText(text)
        for card in self.cards.values():
            card.set_locked(self.running)
        for group in self.groups:
            group.set_locked(self.running)
            group.refresh()
        self.small_drop.setEnabled(not self.running)
        self.clear_button.setEnabled(not self.running)
        self.clear_done_button.setEnabled(not self.running)
        self.clear_done_button.setVisible(0 < done < len(self.cards))
        self.panel.set_state(self.running, pending > 0)

    # ------------------------------------------------------------ xử lý
    def start(self, only=None):
        if self.running:
            return
        jobs = only or [c for c in self.ordered_cards() if c.state == PENDING]
        if not jobs:
            return
        options = self.panel.options()
        warning = ram_warning(options.model)
        if warning and not self.confirm("Máy có thể không đủ RAM", warning + "\n\nVẫn tiếp tục?", "Tiếp tục"):
            return
        if options.output_dir and not Path(options.output_dir).is_dir():
            self.toasts.show("Thư mục lưu không còn tồn tại. Hãy chọn lại.", "error")
            return
        self.batch = jobs
        self.completion.hide()
        self.current, self.batch_started = None, time.monotonic()
        self.progress.set_state(0.0, caption="Đang chuẩn bị...")
        self.progress.show()
        self.worker = Worker(self.transcriber, [(c.key, c.path) for c in jobs], options, self)
        w = self.worker
        w.file_started.connect(self.on_started)
        w.step.connect(self.on_step)
        w.status.connect(self.on_status)
        w.progress.connect(self.on_progress)
        w.file_done.connect(self.on_done)
        w.file_failed.connect(self.on_failed)
        w.file_stopped.connect(self.on_stopped)
        w.batch_done.connect(self.on_batch_done)
        self.refresh()
        if len(jobs) == 1:
            self.busy_toast = self.toasts.show(
                f"Đang bắt đầu chuyển đổi tệp: {short_name(jobs[0].path.name)}...", "busy", 3000)
        if not model_ready(options.model):
            self.toasts.show("Lần đầu dùng mô hình này cần Internet để tải về. Các lần sau chạy ngoại tuyến.",
                             "info", 6000)
        w.start()
        self.clock.start()

    def stop(self):
        if self.worker:
            self.worker.stop_all()
            self.panel.set_state(True, False, stopping=True)

    def on_progress(self, key, base, ceiling, seconds, eta):
        card = self.cards.get(key)
        if card:
            card.meter.smooth.set(base, ceiling, seconds, eta)

    def update_progress(self):
        if not self.running or not self.batch:
            return
        finished = sum(c.state in (DONE, ERROR) for c in self.batch)
        card = self.cards.get(self.current)
        active = card is not None and card.state == RUNNING
        part = card.meter.smooth.value() if active else 0.0
        total = len(self.batch)
        caption = f"Đang xử lý tệp {min(finished + 1, total)}/{total}"
        if active:
            caption += f": {short_name(card.path.name)}"
        caption += f"  ·  đã chạy {span_text(time.monotonic() - self.batch_started)}"
        failed = any(c.state == ERROR for c in self.batch)
        self.progress.set_state(min(0.99, (finished + part) / total), failed, False, caption)

    def dismiss_busy(self):
        if self.busy_toast is not None:
            self.toasts.remove(self.busy_toast)
            self.busy_toast = None

    def on_started(self, key):
        self.current = key
        card = self.cards.get(key)
        if card:
            card.set_running()
            card.set_locked(True)
            if card.group:
                card.group.refresh()
            if not card.group or card.group.body.isVisible():
                self.scroll.widget().layout().activate()
                self.scroll.ensureWidgetVisible(card, 0, 20)
            self.refresh_counts()

    def refresh_counts(self):
        done = sum(c.state in (DONE, ERROR) for c in self.batch)
        self.count.setText(f"Hàng đợi: {len(self.cards)} tệp  ·  đang xử lý {min(done + 1, len(self.batch))}"
                           f"/{len(self.batch)}")

    def on_step(self, key, step, detail):
        card = self.cards.get(key)
        if card:
            card.set_step(step, detail)

    def on_status(self, key, message):
        card = self.cards.get(key)
        if card:
            card.set_note(message)

    def on_done(self, key, result):
        self.dismiss_busy()
        card = self.cards.get(key)
        if card:
            card.set_done(result)
            if card.group:
                card.group.refresh()

    def on_failed(self, key, message):
        self.dismiss_busy()
        card = self.cards.get(key)
        if card:
            card.set_error(message)
            if card.group:
                card.group.refresh()
            self.toasts.show(f"Lỗi khi xử lý tệp: {short_name(card.path.name)}", "error", 4000)

    def on_stopped(self, key):
        card = self.cards.get(key)
        if card:
            card.set_pending("Đã dừng")
            if card.group:
                card.group.refresh()

    def on_batch_done(self, ok, failed, stopped):
        worker, self.worker = self.worker, None
        if worker:
            worker.wait()
            worker.deleteLater()
        self.clock.stop()
        self.dismiss_busy()
        total = len(self.batch)
        self.refresh()
        if stopped:
            message = f"Đã dừng. {ok} trong {total} tệp đã được chuyển thành công."
        elif failed:
            message = (f"Toàn bộ {ok} trong {total} tệp trong hàng đợi đã được chuyển thành công sang văn bản. "
                       "Vui lòng kiểm tra lại tệp lỗi.")
            if not ok:
                message = f"Không chuyển được tệp nào ({failed} lỗi). Rê chuột vào thẻ lỗi để xem chi tiết."
        elif ok == 1:
            card = next(c for c in self.batch if c.state == DONE)
            message = f"Đã chuyển thành công tệp: {short_name(card.path.name)} sang văn bản."
        elif ok:
            message = f"Toàn bộ {ok} tệp trong hàng đợi đã được chuyển thành công sang văn bản."
        else:
            message = "Đã dừng xử lý. Chưa có tệp nào được chuyển."
        if stopped or not (ok or failed):
            self.progress.hide()
        else:
            took = span_text(time.monotonic() - self.batch_started)
            self.progress.set_state(1.0, failed > 0, True, f"Hoàn tất {ok}/{total} tệp trong {took}")
        self.completion.present(message, failed > 0, ok > 0)
        if ok and not stopped:
            self.toasts.show(message, "error" if failed else "ok", 5000, "Mở thư mục", self.open_batch_folder)
        QApplication.alert(self)
        card, self.preview_after = self.cards.get(self.preview_after), None
        if card and card.state == DONE and not stopped:
            QTimer.singleShot(200, lambda: self.card_action("preview", card))

    # ------------------------------------------------------------ thao tác kết quả
    def card_action(self, action, card):
        if action == "remove":
            self.remove_card(card)
        elif action == "stop" and self.worker:
            self.worker.stop_file(card.key)
            card.set_note("Đang dừng...")
        elif action == "retry" and not self.running:
            card.set_retry()
            self.completion.hide()
            self.progress.hide()
            self.refresh()
        elif card.result is None:
            return
        elif action == "copy":
            self.copy_text(card.result.text)
        elif action == "preview":
            PreviewDialog(self, card).exec()
        elif action == "download":
            self.download(card)
        elif action == "folder":
            if card.result.output.exists():
                open_folder(card.result.output)
            else:
                self.toasts.show("Tệp kết quả đã bị di chuyển hoặc xóa.", "error")

    def copy_text(self, text, toasts=None):
        QGuiApplication.clipboard().setText(text)
        (toasts or self.toasts).show("Đã sao chép văn bản vào bộ nhớ tạm.", "ok", 3000)

    def download(self, card, toasts=None):
        result = card.result
        filters = {"txt": "Văn bản (*.txt)", "docx": "Word (*.docx)", "srt": "Phụ đề (*.srt)"}
        ordered = [filters[result.fmt]] + [v for k, v in filters.items() if k != result.fmt]
        start = Path(self.settings.value("download_dir", str(result.output.parent)))
        target, chosen = QFileDialog.getSaveFileName(
            self, "Tải văn bản xuống", str(start / f"{result.source.stem}.{result.fmt}"), ";;".join(ordered))
        if not target:
            return
        target = Path(target)
        fmt = target.suffix.lower().lstrip(".")
        if fmt not in filters:
            fmt = next(k for k, v in filters.items() if v == chosen)
            target = target.with_name(f"{target.name}.{fmt}")
        if fmt == "srt":
            content = result.content if result.fmt == "srt" else exporter.to_srt(result.cues)
        else:
            content = result.text
        try:
            exporter.write_output(target, fmt, content, result.source.name, result.duration,
                                  result.heading, result.show_source)
        except OSError as exc:
            log.exception("Không tải xuống được")
            (toasts or self.toasts).show(f"Không ghi được tệp: {exc.strerror}", "error")
            return
        self.settings.setValue("download_dir", str(target.parent))
        (toasts or self.toasts).show(f"Đã tải văn bản xuống thư mục {target.parent.name} thành công.", "ok", 4000,
                                     "Mở thư mục", lambda: open_folder(target))

    def finished_cards(self):
        return [c for c in self.batch if c.state == DONE]

    def copy_all(self):
        cards = self.finished_cards()
        if cards:
            self.copy_text("\n\n".join(f"{c.path.name}\n{c.result.text}" if len(cards) > 1 else c.result.text
                                       for c in cards))

    def export_all_docx(self):
        written, failed, last = 0, 0, None
        for card in self.finished_cards():
            result = card.result
            try:
                last = exporter.unique_path(result.output.parent, result.source.stem, "docx")
                exporter.write_output(last, "docx", result.text, result.source.name, result.duration,
                                      result.heading, result.show_source)
                written += 1
            except OSError:
                log.exception("Không xuất được .docx cho %s", result.source)
                failed += 1
        if written:
            self.toasts.show(f"Đã xuất {written} tệp .docx.", "ok", 4000, "Mở thư mục", lambda: open_folder(last))
        if failed:
            self.toasts.show(f"Không xuất được {failed} tệp .docx.", "error")

    def open_batch_folder(self):
        cards = self.finished_cards()
        if cards:
            open_folder(cards[-1].result.output)

    def show_settings(self):
        SettingsDialog(self, self.settings, self.running).exec()

    def confirm(self, title, text, yes) -> bool:
        box = QMessageBox(QMessageBox.Warning, title, text, parent=self)
        accept = box.addButton(yes, QMessageBox.AcceptRole)
        box.addButton("Hủy bỏ", QMessageBox.RejectRole)
        box.exec()
        return box.clickedButton() is accept

    # ------------------------------------------------------------ kéo thả & cửa sổ
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and not self.running:
            e.acceptProposedAction()
            self.big_drop.set_dragging(True)
            self.small_drop.set_dragging(True)

    def dragLeaveEvent(self, e):
        self.big_drop.set_dragging(False)
        self.small_drop.set_dragging(False)

    def dropEvent(self, e):
        self.dragLeaveEvent(None)
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            e.acceptProposedAction()
            self.add_paths(paths)

    def _edges(self, global_pos):
        if self.isMaximized() or self.isFullScreen():
            return Qt.Edges()
        p = self.mapFromGlobal(global_pos)
        edges = Qt.Edges()
        if p.x() < EDGE:
            edges |= Qt.LeftEdge
        if p.x() >= self.width() - EDGE:
            edges |= Qt.RightEdge
        if p.y() < EDGE:
            edges |= Qt.TopEdge
        if p.y() >= self.height() - EDGE:
            edges |= Qt.BottomEdge
        return edges

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.MouseMove, QEvent.MouseButtonPress) and isinstance(obj, QWidget) \
                and obj.window() is self:
            edges = self._edges(event.globalPosition().toPoint())
            if kind == QEvent.MouseButtonPress and event.button() == Qt.LeftButton and edges:
                self.windowHandle().startSystemResize(edges)
                return True
            if kind == QEvent.MouseMove and not event.buttons():
                self._set_edge_cursor(edges)
        elif kind == QEvent.Leave and obj is self:
            self._set_edge_cursor(Qt.Edges())
        return False

    def _set_edge_cursor(self, edges):
        if not edges:
            if self._resizing_cursor:
                QApplication.restoreOverrideCursor()
                self._resizing_cursor = False
            return
        if edges in (Qt.LeftEdge | Qt.TopEdge, Qt.RightEdge | Qt.BottomEdge):
            shape = Qt.SizeFDiagCursor
        elif edges in (Qt.RightEdge | Qt.TopEdge, Qt.LeftEdge | Qt.BottomEdge):
            shape = Qt.SizeBDiagCursor
        elif edges & (Qt.LeftEdge | Qt.RightEdge):
            shape = Qt.SizeHorCursor
        else:
            shape = Qt.SizeVerCursor
        if self._resizing_cursor:
            QApplication.changeOverrideCursor(shape)
        else:
            QApplication.setOverrideCursor(shape)
            self._resizing_cursor = True

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange:
            self.title_bar.sync()

    def closeEvent(self, e):
        if self.worker:
            if not self.confirm("Đang chuyển đổi", "Dừng chuyển đổi và đóng phần mềm?", "Dừng và đóng"):
                e.ignore()
                return
            if self.worker:
                self.clock.stop()
                self.worker.blockSignals(True)
                self.worker.stop_all()
                self.hide()
                self.worker.wait(8000)
        self.settings.sync()
        e.accept()
