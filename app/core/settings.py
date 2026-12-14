# -*- coding: utf-8 -*-
"""用户偏好设置（settings.json，原子写入）。"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from typing import Any, Dict, Optional

from .paths import settings_path

VALID_THEMES = ("light", "dark")
VALID_OUTPUT_MODES = ("source", "custom")
VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


@dataclass
class Settings:
    """全部可持久化的界面/行为设置。"""

    geometry: str = ""  # 主窗口 geometry 的 base64
    theme: str = "light"
    output_mode: str = "source"
    output_dir: str = ""
    suffix: str = "_无水印"
    overwrite: bool = False
    tilt_threshold: float = 0.35
    color_threshold: float = 0.2
    process_xobjects: bool = True
    copy_if_clean: bool = False
    log_level: str = "INFO"
    log_keep_days: int = 14
    log_max_mb: int = 20
    temp_keep_hours: int = 24
    last_open_dir: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Settings":
        known = {field.name for field in fields(cls)}
        kwargs = {key: value for key, value in (data or {}).items() if key in known}
        settings = cls(**kwargs)
        settings.normalize()
        return settings

    def normalize(self) -> None:
        if self.theme not in VALID_THEMES:
            self.theme = "light"
        if self.output_mode not in VALID_OUTPUT_MODES:
            self.output_mode = "source"
        if self.log_level not in VALID_LOG_LEVELS:
            self.log_level = "INFO"
        self.tilt_threshold = float(min(max(float(self.tilt_threshold), 0.05), 0.95))
        self.color_threshold = float(min(max(float(self.color_threshold), 0.05), 0.95))
        self.log_keep_days = int(min(max(int(self.log_keep_days), 1), 365))
        self.log_max_mb = int(min(max(int(self.log_max_mb), 1), 4096))
        self.temp_keep_hours = int(min(max(int(self.temp_keep_hours), 1), 24 * 30))
        if not isinstance(self.suffix, str) or not self.suffix.strip():
            self.suffix = "_无水印"
        if not isinstance(self.output_dir, str):
            self.output_dir = ""
        elif self.output_dir and not os.path.isdir(self.output_dir):
            # 目录已不存在（U 盘拔出、被删除）时回退到源目录，避免误建目录
            self.output_dir = ""
        if self.output_mode == "custom" and not self.output_dir:
            self.output_mode = "source"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def load(cls, path: Optional[str] = None) -> "Settings":
        target = path or settings_path()
        try:
            with open(target, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        return cls.from_dict(data)

    def save(self, path: Optional[str] = None) -> bool:
        target = path or settings_path()
        directory = os.path.dirname(target) or "."
        try:
            os.makedirs(directory, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".settings-", suffix=".json", dir=directory)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self.to_dict(), handle, ensure_ascii=False, indent=2)
            os.replace(tmp, target)
            return True
        except OSError:
            return False
