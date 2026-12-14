# -*- coding: utf-8 -*-
"""路径与文件名处理（跨平台）。"""

from __future__ import annotations

import os
import re
import sys
from typing import Iterable, Optional

APP_SLUG = "watermark-remover"
APP_DISPLAY = "WatermarkRemover"

# Windows / 通用非法文件名字符
_ILLEGAL = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
# 文件名主体的 UTF-8 字节上限（Linux 的 NAME_MAX=255，留出后缀与扩展名余量）
MAX_STEM_BYTES = 240


def is_windows() -> bool:
    return os.name == "nt"


def is_macos() -> bool:
    return sys.platform == "darwin"


def app_data_dir() -> str:
    """应用数据目录（日志、临时文件、配置）。"""
    if is_windows():
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
        return os.path.join(base, APP_DISPLAY)
    if is_macos():
        return os.path.join(os.path.expanduser("~/Library/Application Support"), APP_DISPLAY)
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, APP_SLUG)


def logs_dir(data_dir: Optional[str] = None) -> str:
    return os.path.join(data_dir or app_data_dir(), "logs")


def temp_dir(data_dir: Optional[str] = None) -> str:
    return os.path.join(data_dir or app_data_dir(), "temp")


def settings_path(data_dir: Optional[str] = None) -> str:
    return os.path.join(data_dir or app_data_dir(), "settings.json")


def ensure_dir(path: str) -> str:
    os.makedirs(path, exist_ok=True)
    return path


def sanitize_name(name: str) -> str:
    """去掉文件系统非法字符与首尾空白/点。"""
    cleaned = _ILLEGAL.sub("_", name).strip().rstrip(".")
    return cleaned or "output"


def truncate_utf8(text: str, limit_bytes: int = MAX_STEM_BYTES) -> str:
    """按 UTF-8 字节长度截断，不切断多字节字符。"""
    encoded = text.encode("utf-8")
    if len(encoded) <= limit_bytes:
        return text
    cut = encoded[:limit_bytes]
    # 回退到完整字符边界
    while cut:
        try:
            return cut.decode("utf-8")
        except UnicodeDecodeError:
            cut = cut[:-1]
    return ""


def build_output_name(src_stem: str, suffix: str = "_无水印", ext: str = ".pdf") -> str:
    """根据源文件名生成输出文件名，保证总长度可控。"""
    stem = sanitize_name(src_stem)
    if ext and stem.lower().endswith(ext.lower()):
        stem = stem[: -len(ext)]
    suffix = suffix or ""
    if suffix:
        stem = "%s%s" % (stem, suffix)
    stem = truncate_utf8(stem, MAX_STEM_BYTES)
    return stem + ext


def unique_path(path: str) -> str:
    """目标已存在时自动追加 (1)、(2)…"""
    if not os.path.exists(path):
        return path
    stem, ext = os.path.splitext(path)
    index = 1
    while True:
        candidate = "%s (%d)%s" % (stem, index, ext)
        if not os.path.exists(candidate):
            return candidate
        index += 1


def is_pdf(path: str) -> bool:
    return os.path.splitext(path)[1].lower() == ".pdf"


def expand_inputs(paths: Iterable[str]) -> list:
    """展开目录里的 PDF（只展开一层），去重并保持顺序。"""
    result = []
    seen = set()
    for raw in paths:
        if not raw:
            continue
        path = os.path.abspath(raw)
        if os.path.isdir(path):
            try:
                names = sorted(os.listdir(path))
            except OSError:
                continue
            for name in names:
                candidate = os.path.join(path, name)
                if os.path.isfile(candidate) and is_pdf(candidate):
                    key = os.path.realpath(candidate)
                    if key not in seen:
                        seen.add(key)
                        result.append(candidate)
            continue
        if not os.path.isfile(path):
            continue
        if not is_pdf(path):
            continue
        key = os.path.realpath(path)
        if key in seen:
            continue
        seen.add(key)
        result.append(path)
    return result


def format_size(num_bytes: float) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    value = float(num_bytes)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return "%d %s" % (int(value), unit)
            return "%.1f %s" % (value, unit)
        value /= 1024.0
    return "%.1f TB" % value


def depth_prefix(path: str, base: Optional[str]) -> str:
    """在 base 下时返回相对路径，否则返回完整路径。"""
    if not base:
        return path
    try:
        rel = os.path.relpath(path, base)
    except ValueError:
        return path
    return path if rel.startswith("..") else rel
