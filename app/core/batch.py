# -*- coding: utf-8 -*-
"""批量处理编排（与界面 / 命令行解耦）。"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional

from .paths import build_output_name, expand_inputs, unique_path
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
)

LOGGER = logging.getLogger(__name__)

EVENT_FILE_START = "file_start"
EVENT_PROGRESS = "progress"
EVENT_FILE_DONE = "file_done"
EVENT_SUMMARY = "summary"


@dataclass
class BatchOptions:
    """一次批量处理的全部参数。"""

    output_mode: str = "source"  # source | custom
    output_dir: str = ""
    suffix: str = "_无水印"
    overwrite: bool = False  # 允许覆盖已有目标文件（source 模式下即覆盖源文件）
    tilt_threshold: float = DEFAULT_TILT_THRESHOLD
    color_threshold: float = DEFAULT_COLOR_THRESHOLD
    process_xobjects: bool = True
    copy_if_clean: bool = False
    password: Optional[str] = None

    def target_for(self, src: str) -> str:
        """计算单个源文件的输出路径。"""
        src_abs = os.path.abspath(src)
        source_dir = os.path.dirname(src_abs)
        if self.output_mode == "custom" and self.output_dir:
            out_dir = os.path.abspath(self.output_dir)
        else:
            out_dir = source_dir
        if self.overwrite:
            name = os.path.basename(src_abs)
            return os.path.join(out_dir, name)
        stem = os.path.splitext(os.path.basename(src_abs))[0]
        candidate = os.path.join(out_dir, build_output_name(stem, self.suffix))
        return unique_path(candidate)


@dataclass
class FileOutcome:
    """单个文件的处理结果。"""

    src: str
    dst: Optional[str]
    status: str
    removed: int = 0
    pages: int = 0
    message: str = ""

    @property
    def name(self) -> str:
        return os.path.basename(self.src)

    @property
    def ok(self) -> bool:
        return self.status in (STATUS_REMOVED, STATUS_CLEAN)


@dataclass
class BatchSummary:
    """整批处理汇总。"""

    total: int = 0
    watermarked: int = 0
    clean: int = 0
    failed: int = 0
    cancelled: bool = False
    outcomes: List[FileOutcome] = field(default_factory=list)

    @property
    def processed(self) -> int:
        return len(self.outcomes)

    @property
    def succeeded(self) -> int:
        return self.watermarked + self.clean

    @property
    def failed_names(self) -> List[str]:
        return [item.name for item in self.outcomes if item.status == STATUS_FAILED]

    def describe(self) -> str:
        return "共 %d 个文件：去水印 %d、无水印 %d、失败 %d%s" % (
            self.total,
            self.watermarked,
            self.clean,
            self.failed,
            "，已取消" if self.cancelled else "",
        )


def _emit(on_event: Optional[Callable[[str, Dict], None]], event: str, payload: Dict) -> None:
    if on_event is None:
        return
    try:
        on_event(event, payload)
    except Exception:  # noqa: BLE001 - 回调异常不影响批处理
        LOGGER.debug("事件回调异常", exc_info=True)


class BatchRunner:
    """把 BatchOptions 应用到一组 PDF 文件上，逐文件上报进度与结果。"""

    def __init__(self, options: BatchOptions) -> None:
        self.options = options

    def prepare(self, inputs: Iterable[str]) -> List[str]:
        files = expand_inputs(inputs)
        LOGGER.info("待处理文件 %d 个", len(files))
        return files

    def run(
        self,
        inputs: Iterable[str],
        on_event: Optional[Callable[[str, Dict], None]] = None,
        cancel: Optional[Callable[[], bool]] = None,
    ) -> BatchSummary:
        files = self.prepare(inputs)
        summary = BatchSummary(total=len(files))
        total = len(files)
        for index, src in enumerate(files):
            if cancel is not None and cancel():
                LOGGER.info("用户取消了剩余任务")
                summary.cancelled = True
                break

            try:
                dst = self.options.target_for(src)
            except Exception as exc:  # noqa: BLE001
                LOGGER.exception("计算输出路径失败: %s", src)
                outcome = FileOutcome(src, None, STATUS_FAILED, message="输出路径无效: %s" % exc)
                summary.outcomes.append(outcome)
                summary.failed += 1
                _emit(on_event, EVENT_FILE_DONE, {"index": index, "total": total, "outcome": outcome})
                continue

            _emit(on_event, EVENT_FILE_START,
                  {"index": index, "total": total, "src": src, "dst": dst,
                   "name": os.path.basename(src)})

            def _progress(page: int, pages: int, _index: int = index) -> None:
                _emit(on_event, EVENT_PROGRESS,
                      {"index": _index, "total": total, "page": page, "pages": pages})

            LOGGER.info("[%d/%d] 开始处理: %s -> %s", index + 1, total, src, dst)
            try:
                result = remove_watermark(
                    src,
                    dst,
                    tilt_threshold=self.options.tilt_threshold,
                    color_threshold=self.options.color_threshold,
                    overwrite=self.options.overwrite,
                    password=self.options.password,
                    process_xobjects=self.options.process_xobjects,
                    copy_if_clean=self.options.copy_if_clean,
                    progress=_progress,
                    cancel=cancel,
                )
            except Exception as exc:  # noqa: BLE001 - 单文件异常不中断整批
                LOGGER.exception("处理失败: %s", src)
                result = RemoveResult(STATUS_FAILED, message="未预料的错误: %s" % exc)

            outcome = FileOutcome(src, result.output_path, result.status, result.removed,
                                  result.pages, result.message)
            summary.outcomes.append(outcome)
            if result.status == STATUS_REMOVED:
                summary.watermarked += 1
            elif result.status == STATUS_CLEAN:
                summary.clean += 1
            elif result.status == STATUS_CANCELLED:
                summary.cancelled = True
            else:
                summary.failed += 1

            level = logging.INFO if result.ok else logging.ERROR
            LOGGER.log(level, "[%d/%d] %s: %s", index + 1, total, outcome.name, result.message)
            _emit(on_event, EVENT_FILE_DONE, {"index": index, "total": total, "outcome": outcome})

            if result.status == STATUS_CANCELLED:
                break

        LOGGER.info("批量完成: %s", summary.describe())
        _emit(on_event, EVENT_SUMMARY, {"summary": summary})
        return summary
