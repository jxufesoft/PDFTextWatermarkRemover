# -*- coding: utf-8 -*-
"""日志与临时文件的自动清理（启动/退出时调用，永不抛异常）。"""

from __future__ import annotations

import logging
import os
import shutil
import time
from typing import Dict

from .paths import logs_dir, temp_dir

LOGGER = logging.getLogger(__name__)


def _age_seconds(path: str) -> float:
    try:
        return time.time() - os.path.getmtime(path)
    except OSError:
        return 0.0


def clean_logs(directory: str, keep_days: int = 14, max_total_bytes: int = 20 * 1024 * 1024) -> Dict[str, int]:
    """删除过期日志，并保证日志目录总量不超过上限（从最旧删起）。"""
    result = {"files": 0, "bytes": 0}
    if not os.path.isdir(directory):
        return result
    try:
        entries = []
        for name in os.listdir(directory):
            path = os.path.join(directory, name)
            if not os.path.isfile(path) or not name.endswith((".log", ".log.1", ".log.2", ".log.3", ".log.4", ".log.5")):
                if not os.path.isfile(path) or ".log" not in name:
                    continue
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            entries.append((os.path.getmtime(path), size, path))
        entries.sort()
        keep_days_seconds = max(int(keep_days), 1) * 24 * 3600
        retained = []
        for mtime, size, path in entries:
            if time.time() - mtime > keep_days_seconds:
                if _try_remove(path):
                    result["files"] += 1
                    result["bytes"] += size
                continue
            retained.append((mtime, size, path))
        # 总量超限时从最旧删起
        total = sum(size for _, size, _ in retained)
        while retained and total > max_total_bytes:
            mtime, size, path = retained.pop(0)
            if _try_remove(path):
                result["files"] += 1
                result["bytes"] += size
                total -= size
    except OSError:
        LOGGER.debug("清理日志目录失败", exc_info=True)
    return result


def clean_temp(directory: str, keep_hours: int = 24) -> Dict[str, int]:
    """删除临时目录中过期的文件与子目录。"""
    result = {"files": 0, "bytes": 0}
    if not os.path.isdir(directory):
        return result
    limit = max(int(keep_hours), 1) * 3600
    try:
        for name in os.listdir(directory):
            path = os.path.join(directory, name)
            if _age_seconds(path) < limit:
                continue
            if os.path.isdir(path) and not os.path.islink(path):
                try:
                    size = _dir_size(path)
                    shutil.rmtree(path, ignore_errors=True)
                    result["files"] += 1
                    result["bytes"] += size
                except OSError:
                    continue
            elif _try_remove(path):
                try:
                    result["bytes"] += os.path.getsize(path)
                except OSError:
                    pass
                result["files"] += 1
    except OSError:
        LOGGER.debug("清理临时目录失败", exc_info=True)
    return result


def _dir_size(directory: str) -> int:
    total = 0
    for root, _dirs, files in os.walk(directory):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                continue
    return total


def _try_remove(path: str) -> bool:
    try:
        if os.path.islink(path) or os.path.isfile(path):
            os.unlink(path)
            return True
        if os.path.isdir(path):
            shutil.rmtree(path, ignore_errors=True)
            return True
    except OSError:
        return False
    return False


def clean_all(
    data_dir: str,
    keep_days: int = 14,
    max_log_mb: int = 20,
    temp_keep_hours: int = 24,
) -> Dict[str, int]:
    """同时清理日志与临时文件，返回合计统计。"""
    logs = clean_logs(logs_dir(data_dir), keep_days=keep_days,
                      max_total_bytes=max(int(max_log_mb), 1) * 1024 * 1024)
    temps = clean_temp(temp_dir(data_dir), keep_hours=temp_keep_hours)
    total = {
        "files": logs["files"] + temps["files"],
        "bytes": logs["bytes"] + temps["bytes"],
    }
    if total["files"]:
        LOGGER.info("已清理过期日志/临时文件 %d 个（%.1f KB）",
                    total["files"], total["bytes"] / 1024.0)
    return total
