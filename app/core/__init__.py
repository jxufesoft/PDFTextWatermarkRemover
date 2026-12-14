# -*- coding: utf-8 -*-
"""核心逻辑（与界面无关，可独立测试）。"""

from .watermark import (
    DEFAULT_COLOR_THRESHOLD,
    DEFAULT_TILT_THRESHOLD,
    STATUS_CANCELLED,
    STATUS_CLEAN,
    STATUS_FAILED,
    STATUS_REMOVED,
    STATUS_SKIPPED,
    RemoveResult,
    remove_watermark,
    scan_watermark,
)

__all__ = [
    "DEFAULT_COLOR_THRESHOLD",
    "DEFAULT_TILT_THRESHOLD",
    "STATUS_CANCELLED",
    "STATUS_CLEAN",
    "STATUS_FAILED",
    "STATUS_REMOVED",
    "STATUS_SKIPPED",
    "RemoveResult",
    "remove_watermark",
    "scan_watermark",
]
