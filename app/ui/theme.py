# -*- coding: utf-8 -*-
"""界面配色与全局样式表（浅色、干净、适度圆角）。"""

from __future__ import annotations

# 主色板
BG = "#f3f5f9"
CARD = "#ffffff"
BORDER = "#dfe5ee"
TEXT = "#1f2937"
MUTED = "#6b7280"
ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"
ACCENT_SOFT = "#e8f0fe"
SUCCESS = "#15803d"
DANGER = "#dc2626"
WARN = "#b45309"
HEADER_BG = "#eef3fb"

FONT_FAMILY = "Noto Sans CJK SC"
FONT_SIZE = 12

_QSS_TEMPLATE = """
QWidget {
    color: @TEXT@;
    font-family: "@FONT@";
    font-size: @SIZE@px;
}
QMainWindow, QDialog {
    background: @BG@;
}
QFrame#headerBar {
    background: @HEADER_BG@;
    border-bottom: 1px solid @BORDER@;
}
QLabel#appTitle {
    font-size: 24px;
    font-weight: 600;
    color: #111827;
}
QLabel#appSubtitle {
    color: @MUTED@;
    font-size: 14px;
}
QLabel#cardTitle {
    font-size: 15px;
    font-weight: 600;
    color: #374151;
}
QFrame#card, QGroupBox {
    background: @CARD@;
    border: 1px solid @BORDER@;
    border-radius: 10px;
}
QGroupBox {
    margin-top: 14px;
    padding: 12px 12px 10px 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: @MUTED@;
    font-weight: 600;
}
QPushButton {
    background: #ffffff;
    border: 1px solid @BORDER@;
    border-radius: 8px;
    padding: 7px 16px;
    color: #374151;
}
QPushButton:hover {
    background: #f8fafc;
    border-color: #c7d2e0;
}
QPushButton:pressed {
    background: #eef2f7;
}
QPushButton:disabled {
    color: #a0a8b4;
    background: #f2f4f8;
}
QPushButton:default {
    border-color: @ACCENT@;
}
QPushButton#primaryButton {
    background: @ACCENT@;
    border: 1px solid @ACCENT@;
    color: #ffffff;
    font-weight: 600;
    padding: 8px 22px;
    border-radius: 9px;
}
QPushButton#primaryButton:hover {
    background: @ACCENT_HOVER@;
    border-color: @ACCENT_HOVER@;
}
QPushButton#primaryButton:pressed {
    background: #1e40af;
}
QPushButton#primaryButton:disabled {
    background: #9db7f5;
    border-color: #9db7f5;
    color: #f3f6ff;
}
QPushButton#dangerButton {
    color: @DANGER@;
}
QPushButton#dangerButton:hover {
    background: #fef2f2;
    border-color: #f3c8c8;
}
QToolButton {
    border: none;
    background: transparent;
    padding: 4px;
}
QToolButton:hover {
    background: #eef2f7;
    border-radius: 6px;
}
QLineEdit, QSpinBox, QComboBox {
    background: #ffffff;
    border: 1px solid @BORDER@;
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: @ACCENT_SOFT@;
    selection-color: @TEXT@;
    min-height: 22px;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: @ACCENT@;
}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    background: #f2f4f8;
    color: #8a94a3;
}
QComboBox::drop-down {
    border: none;
    width: 22px;
}
QComboBox QAbstractItemView {
    background: #ffffff;
    border: 1px solid @BORDER@;
    selection-background-color: @ACCENT_SOFT@;
    selection-color: @TEXT@;
    outline: none;
}
QSpinBox::up-button, QSpinBox::down-button {
    width: 16px;
    border: none;
    background: transparent;
}
QRadioButton, QCheckBox {
    spacing: 6px;
    padding: 2px 0;
}
QRadioButton::indicator, QCheckBox::indicator {
    width: 15px;
    height: 15px;
}
QRadioButton::indicator:hover::unchecked, QCheckBox::indicator:hover::unchecked {
    border-color: @ACCENT@;
}
QTableWidget {
    background: @CARD@;
    border: 1px solid @BORDER@;
    border-radius: 10px;
    gridline-color: #eef2f7;
    selection-background-color: @ACCENT_SOFT@;
    selection-color: @TEXT@;
    alternate-background-color: #f9fbfe;
}
QTableWidget::item {
    padding: 4px 8px;
    border: none;
}
QTableWidget::item:selected {
    background: @ACCENT_SOFT@;
    color: @TEXT@;
}
QHeaderView::section {
    background: #f6f8fc;
    color: @MUTED@;
    border: none;
    border-bottom: 1px solid @BORDER@;
    padding: 6px 8px;
    font-weight: 600;
}
QProgressBar {
    background: #e8edf5;
    border: none;
    border-radius: 7px;
    height: 18px;
    text-align: center;
    color: #334155;
    font-size: 11px;
}
QProgressBar::chunk {
    background: @ACCENT@;
    border-radius: 7px;
}
QPlainTextEdit, QTextEdit {
    background: #fbfcfe;
    border: 1px solid @BORDER@;
    border-radius: 8px;
    padding: 6px;
    color: #374151;
    font-family: "DejaVu Sans Mono", "Noto Sans Mono CJK SC", "Noto Sans CJK SC", monospace;
    font-size: 11px;
}
QScrollBar:vertical {
    background: transparent;
    width: 10px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #cbd5e1;
    border-radius: 5px;
    min-height: 24px;
}
QScrollBar::handle:vertical:hover {
    background: #94a3b8;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar:horizontal {
    background: transparent;
    height: 10px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #cbd5e1;
    border-radius: 5px;
    min-width: 24px;
}
QScrollBar::handle:horizontal:hover {
    background: #94a3b8;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}
QStatusBar {
    background: transparent;
    color: @MUTED@;
}
QLabel#dropHint {
    color: @MUTED@;
    font-size: 15px;
}
QLabel#hintText {
    color: @MUTED@;
    font-size: 14px;
}
QFrame#dropZone {
    background: #f8fafd;
    border: 2px dashed #c3d0e2;
    border-radius: 12px;
}
QFrame#dropZone[dragActive="true"] {
    background: @ACCENT_SOFT@;
    border-color: @ACCENT@;
}
QFrame#dropZone:hover {
    border-color: #9db7e8;
}
QSplitter::handle {
    background: transparent;
    width: 8px;
}
QLabel#statusLine {
    color: @MUTED@;
}
"""


def global_stylesheet() -> str:
    """返回全局 QSS。"""
    mapping = {
        "@BG@": BG,
        "@CARD@": CARD,
        "@BORDER@": BORDER,
        "@TEXT@": TEXT,
        "@MUTED@": MUTED,
        "@ACCENT_HOVER@": ACCENT_HOVER,
        "@ACCENT_SOFT@": ACCENT_SOFT,
        "@ACCENT@": ACCENT,
        "@DANGER@": DANGER,
        "@HEADER_BG@": HEADER_BG,
        "@FONT@": FONT_FAMILY,
        "@SIZE@": str(FONT_SIZE),
    }
    qss = _QSS_TEMPLATE
    for key, value in mapping.items():
        qss = qss.replace(key, value)
    return qss
