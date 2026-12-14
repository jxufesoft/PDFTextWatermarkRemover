# -*- coding: utf-8 -*-
"""命令行入口（可选，便于批处理脚本与无界面环境）。"""

from __future__ import annotations

import argparse
import logging
import os
import sys

from . import __version__
from .core.batch import EVENT_FILE_DONE, BatchOptions, BatchRunner
from .core.cleanup import clean_all
from .core.logging_setup import setup_logging
from .core.paths import app_data_dir, format_size
from .core.watermark import (
    DEFAULT_COLOR_THRESHOLD,
    DEFAULT_TILT_THRESHOLD,
    STATUS_CLEAN,
    STATUS_REMOVED,
    scan_watermark,
)

LOGGER = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="watermark-remover",
        description="去除 PDF 中「倾斜 + 浅色」的文字水印。",
    )
    parser.add_argument("inputs", nargs="*", help="PDF 文件或包含 PDF 的目录（可多个）")
    parser.add_argument("-o", "--outdir", default="", help="输出目录（默认与源文件同目录）")
    parser.add_argument("-s", "--suffix", default="_无水印", help="输出文件名后缀")
    parser.add_argument("--overwrite", action="store_true", help="直接覆盖源文件")
    parser.add_argument("--dry-run", action="store_true", help="只检测水印，不写文件")
    parser.add_argument("--copy-clean", action="store_true", help="无水印的文件也复制到输出目录")
    parser.add_argument("--tilt", type=float, default=DEFAULT_TILT_THRESHOLD,
                        help="倾斜阈值（默认 %(default)s）")
    parser.add_argument("--color", type=float, default=DEFAULT_COLOR_THRESHOLD,
                        help="颜色阈值（默认 %(default)s）")
    parser.add_argument("--no-xobjects", dest="xobjects", action="store_false",
                        default=True, help="不处理 Form XObject 内的水印")
    parser.add_argument("--log-level", default="INFO",
                        choices=["DEBUG", "INFO", "WARNING", "ERROR"], help="日志级别")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    return parser


def _print_outcome(outcome) -> None:
    if outcome.status == STATUS_REMOVED:
        mark = "[去水印]"
    elif outcome.status == STATUS_CLEAN:
        mark = "[无水印]"
    elif outcome.status == "cancelled":
        mark = "[已取消]"
    else:
        mark = "[失败]"
    target = outcome.dst or "-"
    print("%s %s -> %s  %s" % (mark, outcome.src, target, outcome.message))


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    data_dir = app_data_dir()
    setup_logging(data_dir, level=args.log_level, console=False)
    clean_all(data_dir)
    if not args.inputs:
        parser.print_help()
        return 2

    if args.dry_run:
        return _dry_run(args)

    options = BatchOptions(
        output_mode="custom" if args.outdir else "source",
        output_dir=args.outdir,
        suffix=args.suffix,
        overwrite=args.overwrite,
        tilt_threshold=args.tilt,
        color_threshold=args.color,
        process_xobjects=args.xobjects,
        copy_if_clean=args.copy_clean,
    )
    runner = BatchRunner(options)
    files = runner.prepare(args.inputs)
    if not files:
        print("没有找到可处理的 PDF 文件")
        return 2

    def on_event(event, payload):
        if event == EVENT_FILE_DONE:
            _print_outcome(payload["outcome"])

    summary = runner.run(files, on_event=on_event)
    print()
    print(summary.describe())
    return 0 if summary.failed == 0 and not summary.cancelled else 1


def _dry_run(args) -> int:
    from .core.paths import expand_inputs

    files = expand_inputs(args.inputs)
    if not files:
        print("没有找到 PDF 文件")
        return 2
    total_watermark = 0
    for path in files:
        info = scan_watermark(
            path,
            tilt_threshold=args.tilt,
            color_threshold=args.color,
            process_xobjects=args.xobjects,
        )
        total_watermark += info["watermark_text"]
        print("%s  页数=%d  水印文字=%d  正文文字=%d" % (
            path, info["pages"], info["watermark_text"],
            max(info["total_text"] - info["watermark_text"], 0)))
    print()
    print("合计水印文字: %d 处" % total_watermark)
    return 0
