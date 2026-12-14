# -*- coding: utf-8 -*-
"""可复用的界面组件：拖拽区、文件表格、日志面板。"""

from __future__ import annotations

import os

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPlainTextEdit,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.paths import format_size
from ..core.watermark import STATUS_CANCELLED, STATUS_CLEAN, STATUS_FAILED, STATUS_REMOVED
from . import icons
from .theme import BORDER, DANGER, MUTED, SUCCESS, WARN

STATUS_TEXT = {
    "pending": "待处理",
    "processing": "处理中",
    STATUS_REMOVED: "已去水印",
    STATUS_CLEAN: "无水印",
    STATUS_FAILED: "失败",
    STATUS_CANCELLED: "已取消",
}

STATUS_COLORS = {
    "pending": QColor(MUTED),
    "processing": QColor("#2563eb"),
    STATUS_REMOVED: QColor(SUCCESS),
    STATUS_CLEAN: QColor(MUTED),
    STATUS_FAILED: QColor(DANGER),
    STATUS_CANCELLED: QColor(WARN),
}


class DropZone(QFrame):
    """虚线拖拽提示区，接受 PDF 拖放。"""

    filesDropped = Signal(list)
    clicked = Signal()

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(parent)
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setProperty("dragActive", False)
        self.setMinimumHeight(110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(18, 12, 18, 12)
        layout.setSpacing(14)

        self.icon_label = QLabel(self)
        self.icon_label.setPixmap(icons.pixmap(40))
        self.icon_label.setFixedSize(40, 40)
        layout.addWidget(self.icon_label, 0, Qt.AlignVCenter)

        text = QVBoxLayout()
        text.setSpacing(2)
        self.title = QLabel("拖拽 PDF 文件到这里", self)
        self.title.setObjectName("appTitle")
        self.title.setStyleSheet("font-size: 17px; font-weight: 600;")
        self.hint = QLabel("支持多个文件或文件夹；也可以点击此处浏览选择", self)
        self.hint.setObjectName("dropHint")
        text.addWidget(self.title)
        text.addWidget(self.hint)
        layout.addLayout(text, 1)

    # -- 拖放 ------------------------------------------------------------
    def _extract(self, mime) -> list:
        paths = []
        if not mime.hasUrls():
            return paths
        for url in mime.urls():
            local = url.toLocalFile()
            if local:
                paths.append(local)
        return paths

    def dragEnterEvent(self, event) -> None:
        if self._extract(event.mimeData()):
            self.setProperty("dragActive", True)
            self.style().unpolish(self)
            self.style().polish(self)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self.setProperty("dragActive", False)
        self.style().unpolish(self)
        self.style().polish(self)
        event.accept()

    def dropEvent(self, event) -> None:
        self.setProperty("dragActive", False)
        self.style().unpolish(self)
        self.style().polish(self)
        paths = self._extract(event.mimeData())
        if paths:
            self.filesDropped.emit(paths)
            event.acceptProposedAction()
        else:
            event.ignore()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class FileTable(QTableWidget):
    """文件列表：文件名、大小、状态、说明。"""

    COLUMNS = ["文件", "大小", "状态", "说明"]

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(0, len(self.COLUMNS), parent)
        self.setHorizontalHeaderLabels(self.COLUMNS)
        self.verticalHeader().setVisible(False)
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setWordWrap(False)
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.setColumnWidth(3, 260)
        self.verticalHeader().setDefaultSectionSize(34)
        self.setMinimumHeight(190)
        self._busy = False

    # -- 数据 ------------------------------------------------------------
    def _paths(self) -> list:
        paths = []
        for row in range(self.rowCount()):
            item = self.item(row, 0)
            if item is None:
                continue
            paths.append(item.data(Qt.UserRole))
        return paths

    def add_paths(self, paths) -> int:
        existing = set(os.path.abspath(path) for path in self._paths())
        added = 0
        for raw in paths:
            if isinstance(raw, str) and os.path.isdir(raw):
                from ..core.paths import expand_inputs

                candidates = expand_inputs([raw])
            elif isinstance(raw, str) and raw.lower().endswith(".pdf"):
                candidates = [raw]
            elif isinstance(raw, list):
                candidates = [item for item in raw if isinstance(item, str)
                              and item.lower().endswith(".pdf")]
            else:
                candidates = []
            for path in candidates:
                abs_path = os.path.abspath(path)
                if abs_path in existing or not os.path.isfile(abs_path):
                    continue
                existing.add(abs_path)
                self._append_row(abs_path)
                added += 1
        return added

    def _append_row(self, path: str) -> None:
        row = self.rowCount()
        self.insertRow(row)
        name_item = QTableWidgetItem(os.path.basename(path))
        name_item.setData(Qt.UserRole, path)
        name_item.setToolTip(path)
        try:
            size_text = format_size(os.path.getsize(path))
        except OSError:
            size_text = "-"
        self.setItem(row, 0, name_item)
        size_item = QTableWidgetItem(size_text)
        size_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.setItem(row, 1, size_item)
        status_item = QTableWidgetItem(STATUS_TEXT["pending"])
        status_item.setForeground(STATUS_COLORS["pending"])
        self.setItem(row, 2, status_item)
        self.setItem(row, 3, QTableWidgetItem(""))
        self.setRowHeight(row, 34)

    def set_status(self, path: str, status: str, message: str = "") -> None:
        abs_path = os.path.abspath(path)
        for row in range(self.rowCount()):
            item = self.item(row, 0)
            if item is None or item.data(Qt.UserRole) != abs_path:
                continue
            status_item = self.item(row, 2)
            status_item.setText(STATUS_TEXT.get(status, status))
            status_item.setForeground(STATUS_COLORS.get(status, QColor(MUTED)))
            self.item(row, 3).setText(message)
            self.item(row, 3).setToolTip(message)
            return

    def reset_statuses(self) -> None:
        for row in range(self.rowCount()):
            status_item = self.item(row, 2)
            status_item.setText(STATUS_TEXT["pending"])
            status_item.setForeground(STATUS_COLORS["pending"])
            self.item(row, 3).setText("")

    def remove_selected(self) -> int:
        rows = sorted({index.row() for index in self.selectedIndexes()}, reverse=True)
        for row in rows:
            self.removeRow(row)
        return len(rows)

    def clear_all(self) -> None:
        self.setRowCount(0)

    def all_paths(self) -> list:
        return self._paths()

    def count(self) -> int:
        return self.rowCount()

    # -- 状态 ------------------------------------------------------------
    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.setEnabled(not busy)


class LogPanel(QPlainTextEdit):
    """只读日志面板，限制最大行数。"""

    MAX_LINES = 3000

    def __init__(self, parent: QWidget = None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setMaximumBlockCount(self.MAX_LINES)
        self.setMinimumHeight(110)
        self.setPlaceholderText("处理日志会显示在这里……")

    def append_text(self, text: str, level: str = "info") -> None:
        color = {"error": "#dc2626", "warn": "#b45309", "ok": "#15803d"}.get(level)
        if color:
            escaped = (text.replace("&", "&amp;")
                           .replace("<", "&lt;")
                           .replace(">", "&gt;"))
            self.appendHtml('<span style="color:%s; white-space:pre-wrap;">%s</span>' % (color, escaped))
        else:
            self.appendPlainText(text)
