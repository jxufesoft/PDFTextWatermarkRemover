# -*- coding: utf-8 -*-
"""主窗口。"""

from __future__ import annotations

import base64
import logging
import os

from PySide6.QtCore import QByteArray, QObject, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..core.batch import (
    EVENT_FILE_DONE,
    EVENT_FILE_START,
    EVENT_PROGRESS,
    EVENT_SUMMARY,
    BatchOptions,
)
from ..core.cleanup import clean_all
from ..core.paths import format_size, unique_path
from ..core.watermark import (
    STATUS_CANCELLED,
    STATUS_CLEAN,
    STATUS_FAILED,
    STATUS_REMOVED,
)
from . import icons
from .theme import global_stylesheet
from .widgets import DropZone, FileTable, LogPanel
from .worker import EVENT_ERROR, WatermarkWorker

LOGGER = logging.getLogger(__name__)


class _LogEmitter(QObject):
    line = Signal(str, str)


class _GuiLogHandler(logging.Handler):
    """把 logging 记录转发到界面日志面板（线程安全）。"""

    def __init__(self, emitter: _LogEmitter) -> None:
        super().__init__(level=logging.INFO)
        self._emitter = emitter
        self.setFormatter(logging.Formatter("%(asctime)s  %(message)s", "%H:%M:%S"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = self.format(record)
        except Exception:  # noqa: BLE001
            return
        level = record.levelname.lower()
        self._emitter.line.emit(text, level)


class MainWindow(QMainWindow):
    """文件选择 / 参数设置 / 批处理 / 日志。"""

    def __init__(self, settings, data_dir: str, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.data_dir = data_dir
        self.worker = None
        self._running = False
        self._done_count = 0
        self._total = 0
        self._last_outcome = {}

        self.setWindowTitle("PDF通用文字水印去除工具")
        self.setWindowIcon(icons.app_icon())
        self.setAcceptDrops(True)
        self.setMinimumSize(960, 700)
        self.resize(1180, 820)

        self._log_emitter = _LogEmitter()
        self._log_emitter.line.connect(self._append_log)
        self._log_handler = _GuiLogHandler(self._log_emitter)
        logging.getLogger().addHandler(self._log_handler)

        self._build_ui()
        self._restore_settings()
        self._refresh_count()

        self._cleanup_timer = QTimer(self)
        self._cleanup_timer.setInterval(30 * 60 * 1000)
        self._cleanup_timer.timeout.connect(self._periodic_cleanup)
        self._cleanup_timer.start()

    # -- 界面搭建 ---------------------------------------------------------
    def _build_ui(self) -> None:
        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_header())

        body = QWidget(self)
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(16, 14, 16, 8)
        body_layout.setSpacing(10)

        splitter = QSplitter(Qt.Horizontal, body)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self._build_left_card())
        splitter.addWidget(self._build_right_card())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setSizes([640, 340])
        body_layout.addWidget(splitter, 1)

        body_layout.addWidget(self._build_bottom_bar())
        body_layout.addWidget(self._build_log_card())

        outer.addWidget(body, 1)

    def _build_header(self) -> QFrame:
        header = QFrame(self)
        header.setObjectName("headerBar")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(18, 10, 18, 10)
        layout.setSpacing(12)

        logo = QLabel(header)
        logo.setPixmap(icons.logo_pixmap(44))
        logo.setFixedSize(44, 44)
        layout.addWidget(logo, 0, Qt.AlignVCenter)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        title = QLabel("PDF通用文字水印去除工具", header)
        title.setObjectName("appTitle")
        subtitle = QLabel("自动识别并删除 PDF 中「倾斜 + 浅灰」的文字水印，正文保持不动", header)
        subtitle.setObjectName("appSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        layout.addLayout(titles, 1)

        self.version_label = QLabel("v" + __version__, header)
        self.version_label.setObjectName("hintText")
        layout.addWidget(self.version_label, 0, Qt.AlignTop)
        return header

    def _card(self, parent) -> QFrame:
        card = QFrame(parent)
        card.setObjectName("card")
        return card

    def _build_left_card(self) -> QFrame:
        card = self._card(self)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(8)

        head = QHBoxLayout()
        self.count_label = QLabel("待处理文件", card)
        self.count_label.setObjectName("cardTitle")
        head.addWidget(self.count_label)
        head.addStretch(1)
        layout.addLayout(head)

        self.drop_zone = DropZone(card)
        self.drop_zone.filesDropped.connect(self.add_files)
        self.drop_zone.clicked.connect(self.choose_files)
        layout.addWidget(self.drop_zone)

        self.table = FileTable(card)
        layout.addWidget(self.table, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.add_files_btn = QPushButton("添加文件", card)
        self.add_folder_btn = QPushButton("添加文件夹", card)
        self.remove_btn = QPushButton("移除所选", card)
        self.clear_btn = QPushButton("清空列表", card)
        self.clear_btn.setObjectName("dangerButton")
        for button in (self.add_files_btn, self.add_folder_btn,
                       self.remove_btn, self.clear_btn):
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.add_files_btn.clicked.connect(self.choose_files)
        self.add_folder_btn.clicked.connect(self.choose_folder)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.clear_btn.clicked.connect(self._clear_files)
        return card

    def _build_right_card(self) -> QFrame:
        card = self._card(self)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        title = QLabel("输出与参数", card)
        title.setObjectName("cardTitle")
        layout.addWidget(title)

        output_group = QGroupBox("输出位置", card)
        out_layout = QVBoxLayout(output_group)
        out_layout.setContentsMargins(10, 14, 10, 10)
        out_layout.setSpacing(6)
        self.mode_source = QRadioButton("与源文件同目录（默认）", output_group)
        self.mode_custom = QRadioButton("指定输出目录", output_group)
        out_layout.addWidget(self.mode_source)
        dir_row = QHBoxLayout()
        dir_row.setSpacing(6)
        self.output_edit = QLineEdit(output_group)
        self.output_edit.setPlaceholderText("选择输出目录……")
        self.browse_btn = QPushButton("浏览…", output_group)
        dir_row.addWidget(self.output_edit, 1)
        dir_row.addWidget(self.browse_btn)
        out_layout.addSpacing(2)
        out_layout.addWidget(self.mode_custom)
        out_layout.addLayout(dir_row)
        self.browse_btn.clicked.connect(self._choose_output_dir)
        self.mode_source.toggled.connect(self._update_output_widgets)
        self.mode_custom.toggled.connect(self._update_output_widgets)
        layout.addWidget(output_group)

        advanced = QGroupBox("处理选项", card)
        adv = QVBoxLayout(advanced)
        adv.setContentsMargins(10, 14, 10, 10)
        adv.setSpacing(6)

        suffix_row = QHBoxLayout()
        suffix_row.setSpacing(6)
        suffix_label = QLabel("文件名后缀", advanced)
        self.suffix_edit = QLineEdit(advanced)
        self.suffix_edit.setPlaceholderText("例如 _无水印")
        suffix_row.addWidget(suffix_label)
        suffix_row.addWidget(self.suffix_edit, 1)
        adv.addLayout(suffix_row)

        self.overwrite_check = QCheckBox("直接覆盖源文件（不生成新文件，谨慎）", advanced)
        self.copy_clean_check = QCheckBox("无水印的文件也复制到输出目录", advanced)
        self.xobjects_check = QCheckBox("同时处理嵌入的 Form XObject 水印", advanced)
        adv.addWidget(self.overwrite_check)
        adv.addWidget(self.copy_clean_check)
        adv.addWidget(self.xobjects_check)

        threshold_row = QHBoxLayout()
        threshold_row.setSpacing(6)
        threshold_row.addWidget(QLabel("倾斜阈值", advanced))
        self.tilt_spin = QSpinBox(advanced)
        self.tilt_spin.setRange(5, 95)
        self.tilt_spin.setSuffix(" %")
        self.tilt_spin.setToolTip("内容流矩阵中 b/c 绝对值超过该比例视为倾斜文字（默认 35%）")
        threshold_row.addWidget(self.tilt_spin)
        threshold_row.addSpacing(8)
        threshold_row.addWidget(QLabel("颜色阈值", advanced))
        self.color_spin = QSpinBox(advanced)
        self.color_spin.setRange(5, 95)
        self.color_spin.setSuffix(" %")
        self.color_spin.setToolTip("文字颜色亮度高于该比例视为浅色（默认 20%）")
        threshold_row.addWidget(self.color_spin)
        threshold_row.addStretch(1)
        adv.addLayout(threshold_row)

        password_row = QHBoxLayout()
        password_row.setSpacing(6)
        password_row.addWidget(QLabel("打开密码", advanced))
        self.password_edit = QLineEdit(advanced)
        self.password_edit.setEchoMode(QLineEdit.Password)
        self.password_edit.setPlaceholderText("仅加密 PDF 需要，可留空")
        password_row.addWidget(self.password_edit, 1)
        adv.addLayout(password_row)

        layout.addWidget(advanced)
        layout.addStretch(1)

        self.about_label = QLabel(
            "提示：默认规则只删除「倾斜且浅灰」的文字，正文与图片不受影响。", card)
        self.about_label.setObjectName("hintText")
        self.about_label.setWordWrap(True)
        layout.addWidget(self.about_label)
        return card

    def _build_bottom_bar(self) -> QWidget:
        bar = QWidget(self)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(10)

        progress_col = QVBoxLayout()
        progress_col.setSpacing(4)
        self.progress = QProgressBar(bar)
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFormat("%v / %m")
        progress_col.addWidget(self.progress)

        self.status_label = QLabel("准备就绪", bar)
        self.status_label.setObjectName("statusLine")
        progress_col.addWidget(self.status_label)
        layout.addLayout(progress_col, 1)

        self.start_btn = QPushButton("开始处理", bar)
        self.start_btn.setObjectName("primaryButton")
        self.start_btn.setMinimumWidth(120)
        self.cancel_btn = QPushButton("取消", bar)
        self.cancel_btn.setEnabled(False)
        self.open_btn = QPushButton("打开输出目录", bar)
        layout.addWidget(self.start_btn)
        layout.addWidget(self.cancel_btn)
        layout.addWidget(self.open_btn)

        self.start_btn.clicked.connect(self.start_processing)
        self.cancel_btn.clicked.connect(self.cancel_processing)
        self.open_btn.clicked.connect(self.open_output_dir)
        return bar

    def _build_log_card(self) -> QFrame:
        card = self._card(self)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 8, 14, 10)
        layout.setSpacing(6)

        head = QHBoxLayout()
        title = QLabel("运行日志", card)
        title.setObjectName("cardTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.log_toggle = QCheckBox("显示日志", card)
        self.log_toggle.setChecked(True)
        self.log_file_btn = QPushButton("打开日志文件", card)
        self.log_file_btn.setEnabled(False)
        head.addWidget(self.log_toggle)
        head.addWidget(self.log_file_btn)
        layout.addLayout(head)

        self.log_panel = LogPanel(card)
        layout.addWidget(self.log_panel)
        self.log_toggle.toggled.connect(self.log_panel.setVisible)
        self.log_file_btn.clicked.connect(self._open_log_file)
        return card

    # -- 设置恢复/保存 ----------------------------------------------------
    def _restore_settings(self) -> None:
        s = self.settings
        if s.geometry:
            try:
                data = base64.b64decode(s.geometry.encode("ascii"))
                self.restoreGeometry(QByteArray(data))
            except Exception:  # noqa: BLE001
                pass
        self.mode_source.setChecked(s.output_mode != "custom")
        self.mode_custom.setChecked(s.output_mode == "custom")
        self.output_edit.setText(s.output_dir or "")
        self.suffix_edit.setText(s.suffix or "_无水印")
        self.overwrite_check.setChecked(bool(s.overwrite))
        self.copy_clean_check.setChecked(bool(s.copy_if_clean))
        self.xobjects_check.setChecked(bool(s.process_xobjects))
        self.tilt_spin.setValue(int(round(float(s.tilt_threshold) * 100)))
        self.color_spin.setValue(int(round(float(s.color_threshold) * 100)))
        self._update_output_widgets()

    def collect_settings(self):
        s = self.settings
        s.output_mode = "custom" if self.mode_custom.isChecked() else "source"
        s.output_dir = self.output_edit.text().strip()
        s.suffix = self.suffix_edit.text()
        s.overwrite = self.overwrite_check.isChecked()
        s.copy_if_clean = self.copy_clean_check.isChecked()
        s.process_xobjects = self.xobjects_check.isChecked()
        s.tilt_threshold = self.tilt_spin.value() / 100.0
        s.color_threshold = self.color_spin.value() / 100.0
        return s

    def _save_geometry(self) -> None:
        try:
            geometry = bytes(self.saveGeometry())
            self.settings.geometry = base64.b64encode(geometry).decode("ascii")
        except Exception:  # noqa: BLE001
            self.settings.geometry = ""

    # -- 文件列表 ---------------------------------------------------------
    def choose_files(self) -> None:
        start_dir = self.settings.last_open_dir or os.path.expanduser("~")
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择 PDF 文件", start_dir, "PDF 文件 (*.pdf)")
        if files:
            self.settings.last_open_dir = os.path.dirname(files[0])
            self.add_files(files)

    def choose_folder(self) -> None:
        start_dir = self.settings.last_open_dir or os.path.expanduser("~")
        folder = QFileDialog.getExistingDirectory(self, "选择包含 PDF 的文件夹", start_dir)
        if folder:
            self.settings.last_open_dir = folder
            self.add_files([folder])

    def add_files(self, paths) -> int:
        if self._running:
            return 0
        added = self.table.add_paths(paths)
        if added:
            self._append_log("已添加 %d 个 PDF 文件" % added)
            self.status_label.setText("已添加 %d 个文件" % added)
        elif self.table.count() == 0:
            self.status_label.setText("没有可添加的 PDF 文件")
        self._refresh_count()
        return added

    def _remove_selected(self) -> None:
        removed = self.table.remove_selected()
        if removed:
            self.status_label.setText("已移除 %d 个文件" % removed)
        self._refresh_count()

    def _clear_files(self) -> None:
        self.table.clear_all()
        self._refresh_count()
        self.status_label.setText("列表已清空")

    def _refresh_count(self) -> None:
        count = self.table.count()
        total = 0
        for path in self.table.all_paths():
            try:
                total += os.path.getsize(path)
            except OSError:
                pass
        if count:
            self.count_label.setText("待处理文件 · %d 个 · 共 %s" % (count, format_size(total)))
        else:
            self.count_label.setText("待处理文件 · 暂无")

    # -- 拖拽 -------------------------------------------------------------
    def dragEnterEvent(self, event) -> None:
        if self._running:
            event.ignore()
            return
        mime = event.mimeData()
        if mime.hasUrls():
            for url in mime.urls():
                local = url.toLocalFile()
                if local and (os.path.isdir(local) or local.lower().endswith(".pdf")):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event) -> None:
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.toLocalFile()]
        if paths:
            self.add_files(paths)
            event.acceptProposedAction()
        else:
            event.ignore()

    # -- 输出目录 ---------------------------------------------------------
    def _choose_output_dir(self) -> None:
        start_dir = self.output_edit.text().strip() or self.settings.last_open_dir or os.path.expanduser("~")
        folder = QFileDialog.getExistingDirectory(self, "选择输出目录", start_dir)
        if folder:
            self.output_edit.setText(folder)
            self.mode_custom.setChecked(True)
            self.settings.last_open_dir = folder

    def _update_output_widgets(self) -> None:
        custom = self.mode_custom.isChecked()
        self.output_edit.setEnabled(custom)
        self.browse_btn.setEnabled(custom)

    # -- 处理流程 ---------------------------------------------------------
    def start_processing(self) -> None:
        if self._running:
            return
        paths = self.table.all_paths()
        if not paths:
            QMessageBox.warning(self, "没有文件", "请先添加需要处理的 PDF 文件。")
            return

        mode = "custom" if self.mode_custom.isChecked() else "source"
        output_dir = self.output_edit.text().strip()
        if mode == "custom":
            if not output_dir:
                QMessageBox.warning(self, "缺少输出目录", "请选择或填写输出目录，或改回「与源文件同目录」。")
                return
            output_dir = os.path.abspath(output_dir)
            if not os.path.isdir(output_dir):
                try:
                    os.makedirs(output_dir, exist_ok=True)
                except OSError as exc:
                    QMessageBox.critical(self, "无法创建输出目录", "无法创建目录：%s" % exc)
                    return
        overwrite = self.overwrite_check.isChecked()
        if overwrite:
            answer = QMessageBox.question(
                self, "覆盖源文件？",
                "已勾选「直接覆盖源文件」，处理结果将写回原 PDF（失败时源文件不受影响）。"
                "确定继续吗？")
            if answer != QMessageBox.Yes:
                return

        options = BatchOptions(
            output_mode=mode,
            output_dir=output_dir,
            suffix=self.suffix_edit.text(),
            overwrite=overwrite,
            tilt_threshold=self.tilt_spin.value() / 100.0,
            color_threshold=self.color_spin.value() / 100.0,
            process_xobjects=self.xobjects_check.isChecked(),
            copy_if_clean=self.copy_clean_check.isChecked(),
            password=self.password_edit.text() or None,
        )

        self.table.reset_statuses()
        self._last_outcome = {}
        self._done_count = 0
        self._total = len(paths)
        self.progress.setRange(0, self._total)
        self.progress.setValue(0)
        self._set_running(True)
        self._append_log("开始处理 %d 个文件……" % self._total)
        self.status_label.setText("正在处理 0 / %d" % self._total)

        self.worker = WatermarkWorker(options, paths, self)
        self.worker.notify.connect(self._on_worker_event)
        self.worker.finished.connect(self._on_worker_finished)
        self.worker.start()

    def cancel_processing(self) -> None:
        if self.worker is not None:
            self.worker.cancel()
            self.cancel_btn.setEnabled(False)
            self.status_label.setText("正在取消，等待当前文件处理完成……")
            self._append_log("用户请求取消", "warn")

    def _orchestrate(self, event, payload) -> None:  # pragma: no cover - 兼容旧接口
        self._on_worker_event(event, payload)

    def _on_worker_event(self, event, payload) -> None:
        if event == EVENT_FILE_START:
            self._done_count = payload.get("index", 0)
            src = payload.get("src")
            name = payload.get("name") or os.path.basename(src or "")
            if src:
                self.table.set_status(src, "processing", "")
            self.status_label.setText(
                "正在处理 %d / %d：%s" % (payload.get("index", 0) + 1, payload.get("total", 0), name))
        elif event == EVENT_PROGRESS:
            index = payload.get("index", 0)
            page = payload.get("page", 0)
            pages = payload.get("pages", 0)
            self.status_label.setText(
                "正在处理 %d / %d：第 %d / %d 页" % (index + 1, payload.get("total", 0), page, pages))
        elif event == EVENT_FILE_DONE:
            self._handle_file_done(payload)
        elif event == EVENT_SUMMARY:
            summary = payload.get("summary")
            if summary is not None:
                self._append_log(summary.describe(), "ok" if not summary.failed else "warn")
                self.status_label.setText(summary.describe())
        elif event == EVENT_ERROR:
            self._append_log("处理出错：" + str(payload.get("message", "")), "error")
            QMessageBox.critical(self, "处理出错", "处理过程中出现错误：\n%s" % payload.get("message", ""))

    def _handle_file_done(self, payload) -> None:
        outcome = payload.get("outcome")
        if outcome is None:
            return
        self._last_outcome[outcome.src] = outcome
        index = payload.get("index", 0) + 1
        self.progress.setValue(min(index, self._total))
        self._done_count = index

        message = outcome.message or ""
        if outcome.status == STATUS_REMOVED:
            detail = "删除 %d 处水印" % outcome.removed
            if outcome.dst:
                detail += " -> " + os.path.basename(outcome.dst)
            self._append_log("[%d/%d] %s：%s" % (index, self._total, outcome.name, detail), "ok")
        elif outcome.status == STATUS_CLEAN:
            self._append_log("[%d/%d] %s：未检测到水印" % (index, self._total, outcome.name))
        elif outcome.status == STATUS_CANCELLED:
            self._append_log("[%d/%d] %s：已取消" % (index, self._total, outcome.name), "warn")
        else:
            self._append_log("[%d/%d] %s：%s" % (index, self._total, outcome.name, message), "error")
        self.table.set_status(outcome.src, outcome.status, message)
        self.status_label.setText("处理进度 %d / %d" % (index, self._total))

    def _on_worker_finished(self) -> None:
        self._set_running(False)
        self.worker = None
        self._save_geometry()
        self.settings.save()
        self._refresh_count()

    def _set_running(self, running: bool) -> None:
        self._running = running
        for widget in (self.start_btn, self.add_files_btn, self.add_folder_btn,
                       self.remove_btn, self.clear_btn, self.browse_btn,
                       self.suffix_edit, self.output_edit, self.mode_source,
                       self.mode_custom, self.overwrite_check, self.copy_clean_check,
                       self.xobjects_check, self.tilt_spin, self.color_spin,
                       self.password_edit):
            widget.setEnabled(not running)
        self.cancel_btn.setEnabled(running)
        self.table.set_busy(running)
        if not running:
            self._update_output_widgets()

    # -- 其它操作 ---------------------------------------------------------
    def open_output_dir(self) -> None:
        mode = "custom" if self.mode_custom.isChecked() else "source"
        directory = ""
        if mode == "custom":
            directory = self.output_edit.text().strip()
        else:
            paths = self.table.all_paths()
            if paths:
                directory = os.path.dirname(os.path.abspath(paths[0]))
            elif self.settings.last_open_dir:
                directory = self.settings.last_open_dir
        if not directory or not os.path.isdir(directory):
            directory = os.path.expanduser("~")
        QDesktopServices.openUrl(QUrl.fromLocalFile(directory))

    def _open_log_file(self) -> None:
        from ..core.paths import logs_dir

        target = os.path.join(logs_dir(self.data_dir), "app.log")
        if os.path.isfile(target):
            QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    def _append_log(self, text: str, level: str = "info") -> None:
        self.log_panel.append_text(text, level)
        self.log_file_btn.setEnabled(True)

    def _periodic_cleanup(self) -> None:
        try:
            result = clean_all(
                self.data_dir,
                keep_days=self.settings.log_keep_days,
                max_log_mb=self.settings.log_max_mb,
                temp_keep_hours=self.settings.temp_keep_hours,
            )
            if result.get("files"):
                LOGGER.info("定期清理：%d 个文件 / %.1f KB", result["files"], result.get("bytes", 0) / 1024.0)
        except Exception:  # noqa: BLE001
            LOGGER.exception("定期清理失败")

    def closeEvent(self, event) -> None:
        if self.worker is not None:
            self.worker.cancel()
            self.worker.wait(4000)
        self._save_geometry()
        self.collect_settings()
        self.settings.save()
        try:
            logging.getLogger().removeHandler(self._log_handler)
        except Exception:  # noqa: BLE001
            pass
        super().closeEvent(event)
