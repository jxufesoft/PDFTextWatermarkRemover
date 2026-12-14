#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PDF通用文字水印去除工具 —— 桌面应用入口。"""

from __future__ import annotations

import os
import sys


def _ensure_project_root() -> str:
    root = os.path.dirname(os.path.abspath(__file__))
    if root not in sys.path:
        sys.path.insert(0, root)
    return root


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--version" in argv or "-V" in argv:
        from app import __version__

        print("watermark-remover %s" % __version__)
        return 0
    if "--cli" in argv:
        argv.remove("--cli")
        from app.cli import main as cli_main

        return cli_main(argv)

    root = _ensure_project_root()
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

    from app.core.cleanup import clean_all
    from app.core.logging_setup import setup_logging
    from app.core.paths import app_data_dir
    from app.core.settings import Settings

    data_dir = app_data_dir()
    settings = Settings.load()
    log_path = setup_logging(data_dir, level=settings.log_level,
                             max_mb=settings.log_max_mb)
    cleanup = clean_all(data_dir, keep_days=settings.log_keep_days,
                        max_log_mb=settings.log_max_mb,
                        temp_keep_hours=settings.temp_keep_hours)

    import logging
    logger = logging.getLogger("app.main")
    logger.info("启动 watermark-remover（日志：%s）", log_path)
    logger.info("数据目录：%s；本次清理：%d 个文件 / %.1f KB", data_dir,
                cleanup["files"], cleanup["bytes"] / 1024.0)

    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:  # pragma: no cover - 环境缺失提示
        sys.stderr.write("缺少 PySide6，请先运行 bootstrap.py 初始化环境：%s\n" % exc)
        return 1

    from app.ui.main_window import MainWindow
    from app.ui.theme import FONT_SIZE, global_stylesheet

    app = QApplication(sys.argv[:1] + argv)
    app.setStyleSheet(global_stylesheet())
    try:
        from PySide6.QtGui import QFont

        app.setFont(QFont("Noto Sans CJK SC", FONT_SIZE))
    except Exception:  # noqa: BLE001
        pass
    app.setApplicationName("watermark-remover")
    app.setApplicationDisplayName("PDF通用文字水印去除工具")
    app.setOrganizationName("watermark-remover")
    app.setQuitOnLastWindowClosed(True)

    window = MainWindow(settings=settings, data_dir=data_dir)
    for path in argv:
        if os.path.isfile(path) and path.lower().endswith(".pdf"):
            window.add_files([path])
    window.show()
    code = app.exec()
    logger.info("退出，返回码 %d", code)
    return code


if __name__ == "__main__":
    sys.exit(main())
