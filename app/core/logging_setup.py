# -*- coding: utf-8 -*-
"""日志初始化（滚动文件 + 控制台）。"""

from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from typing import Optional

from .paths import logs_dir

LOG_FILENAME = "app.log"
LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
DEFAULT_MAX_MB = 20
DEFAULT_BACKUPS = 5

_INITIALIZED = False


def log_file_path(data_dir: Optional[str] = None) -> str:
    return os.path.join(logs_dir(data_dir), LOG_FILENAME)


def setup_logging(
    data_dir: Optional[str] = None,
    level: str = "INFO",
    max_mb: int = DEFAULT_MAX_MB,
    backups: int = DEFAULT_BACKUPS,
    console: bool = True,
) -> str:
    """初始化根日志器，返回日志文件路径。

    重复调用会替换已有 handler（便于界面中切换日志级别）。
    """
    global _INITIALIZED
    directory = logs_dir(data_dir)
    os.makedirs(directory, exist_ok=True)
    target = os.path.join(directory, LOG_FILENAME)

    root = logging.getLogger()
    root.setLevel(getattr(logging, str(level).upper(), logging.INFO))
    for handler in list(root.handlers):
        root.removeHandler(handler)
        try:
            handler.close()
        except Exception:  # noqa: BLE001
            pass

    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)

    file_handler = RotatingFileHandler(
        target,
        maxBytes=max(int(max_mb), 1) * 1024 * 1024,
        backupCount=max(int(backups), 1),
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(logging.DEBUG)
    root.addHandler(file_handler)

    if console and sys.stderr is not None:
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        stream.setLevel(getattr(logging, str(level).upper(), logging.INFO))
        root.addHandler(stream)

    # 降噪：第三方库的 INFO 日志不进主日志
    logging.getLogger("pikepdf._core").setLevel(logging.WARNING)
    logging.getLogger("PIL").setLevel(logging.WARNING)

    _INITIALIZED = True
    logging.getLogger(__name__).info("日志初始化完成: %s", target)
    return target
