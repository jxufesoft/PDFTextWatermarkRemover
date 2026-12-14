# -*- coding: utf-8 -*-
"""程序内绘制的图标与徽标（不依赖外部图片资源）。"""

from __future__ import annotations

import os

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from .theme import ACCENT


def _draw_icon(painter: QPainter, size: int) -> None:
    unit = size / 64.0
    painter.setRenderHint(QPainter.Antialiasing, True)

    # 圆角方形背景：蓝色渐变
    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0.0, QColor("#3b82f6"))
    gradient.setColorAt(1.0, QColor("#1d4ed8"))
    painter.setPen(Qt.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(QRectF(0, 0, size, size), 14 * unit, 14 * unit)

    # 白色纸张
    page = QRectF(14 * unit, 12 * unit, 36 * unit, 42 * unit)
    painter.setBrush(QColor("#ffffff"))
    painter.drawRoundedRect(page, 3 * unit, 3 * unit)

    # 纸上的文字线（浅灰）
    pen = QPen(QColor("#9aa8bb"))
    pen.setWidthF(2.2 * unit)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    for index, width in enumerate((22, 22, 16)):
        y = (21 + index * 7) * unit
        painter.drawLine(QPointF(20 * unit, y), QPointF((20 + width) * unit, y))

    # 淡红色“水”痕，用半透明粗线示意
    pen = QPen(QColor(239, 68, 68, 150))
    pen.setWidthF(3.4 * unit)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    painter.drawLine(QPointF(19 * unit, 32 * unit), QPointF(45 * unit, 32 * unit))
    painter.drawLine(QPointF(24 * unit, 24 * unit), QPointF(40 * unit, 24 * unit))
    painter.drawLine(QPointF(24 * unit, 40 * unit), QPointF(40 * unit, 40 * unit))

    # 红色删除斜杠
    pen = QPen(QColor("#ef4444"))
    pen.setWidthF(4.6 * unit)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    painter.drawLine(QPointF(17 * unit, 50 * unit), QPointF(47 * unit, 18 * unit))


def pixmap(size: int) -> QPixmap:
    """绘制指定边长的图标位图。"""
    size = max(8, int(size))
    canvas = QPixmap(size, size)
    canvas.fill(Qt.transparent)
    painter = QPainter(canvas)
    try:
        _draw_icon(painter, size)
    finally:
        painter.end()
    return canvas


def app_icon() -> QIcon:
    """多尺寸 QIcon，用于窗口与任务栏。"""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(pixmap(size))
    return icon


def logo_pixmap(size: int = 44) -> QPixmap:
    """标题栏徽标。"""
    return pixmap(size)


def write_png(path: str, size: int = 256) -> str:
    """把图标写到 PNG 文件（打包脚本使用）。"""
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    canvas = pixmap(size)
    if not canvas.save(path, "PNG"):
        raise IOError("无法写入图标文件: %s" % path)
    return path
