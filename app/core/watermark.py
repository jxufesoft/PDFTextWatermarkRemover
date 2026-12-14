# -*- coding: utf-8 -*-
"""PDF 水印移除核心（pikepdf 内容流过滤算法）。

算法来源：办公系统 PDF 预处理脚本中的 pdf_remove_watermark 实现。
保留原判定规则（文字同时满足「倾斜」与「浅色」才删除），并做工程化增强：

* q/Q 图形状态栈正确保存与恢复颜色、倾斜状态，避免状态串页；
* 颜色算子覆盖 g/rg/k 与 sc/scn（含 SC/SCN、灰度/RGB/CMYK 三种分量数）；
* 正文流与 Form XObject 都处理（递归，深度受限）——水印常被包进 XObject；
* 写回内容流不压缩，交由 pikepdf.save(compress_streams=True) 统一 Flate 压缩；
* 同目录临时文件 + os.replace 原子写入，失败不会破坏原文件；
* 支持进度回调、取消回调；
* scan_watermark 干跑扫描，判断是否需要去水印而不落盘。

判定规则：
    tilted = |b| > tilt_threshold 或 |c| > tilt_threshold（来自最近一次 cm/Tm 的 b、c）
    light  = 颜色为浅灰色（所有分量 > color_threshold 且近似等亮度，见 _rgb_is_light）
    文本算子（Tj/TJ/'/"）同时满足 tilted 与 light 时整条丢弃。

与参考实现的差异：参考实现只要任一分量 > 阈值就算浅色，导致「红色斜置文字」
（如铁路电子发票的红色发票监制章文字）会被一并删除；本实现要求颜色接近灰色，
避免误删非水印的彩色斜排文字。
"""

from __future__ import annotations

import logging
import os
import tempfile
from dataclasses import dataclass
from typing import Callable, Dict, Iterable, List, Optional, Tuple

import pikepdf

LOGGER = logging.getLogger(__name__)

DEFAULT_TILT_THRESHOLD = 0.35
DEFAULT_COLOR_THRESHOLD = 0.2
GRAY_TOLERANCE = 0.25
MAX_XOBJECT_DEPTH = 6

STATUS_REMOVED = "removed"
STATUS_CLEAN = "clean"
STATUS_SKIPPED = "skipped"
STATUS_FAILED = "failed"
STATUS_CANCELLED = "cancelled"

TEXT_OPERATORS = ("Tj", "TJ", "'", '"')
COLOR_OPERATORS = ("g", "G", "rg", "RG", "k", "K", "sc", "SC", "scn", "SCN")


@dataclass
class RemoveResult:
    """单个文件处理结果。"""

    status: str
    removed: int = 0
    pages: int = 0
    remaining: int = 0
    output_path: Optional[str] = None
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status in (STATUS_REMOVED, STATUS_CLEAN)

    @property
    def was_watermarked(self) -> bool:
        return self.status == STATUS_REMOVED


def _num(value) -> Optional[float]:
    """尽量把内容流操作数转为 float（支持 Decimal / int / float）。"""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _gray_is_light(value: Optional[float], color_threshold: float) -> Optional[bool]:
    if value is None:
        return None
    return value > color_threshold


def _rgb_is_light(values: List[float], color_threshold: float) -> bool:
    """浅灰色判定：所有分量都 > 阈值，且分量之间接近等亮度（灰色系）。"""
    if not values or any(component <= color_threshold for component in values):
        return False
    return (max(values) - min(values)) <= GRAY_TOLERANCE


def _cmyk_is_light(values: List[float], color_threshold: float) -> bool:
    """CMYK 转换为近似 RGB 后套用灰度判定。"""
    if len(values) < 4:
        return _rgb_is_light(values, color_threshold)
    c, m, y, k = values[:4]
    rgb = [(1.0 - c) * (1.0 - k), (1.0 - m) * (1.0 - k), (1.0 - y) * (1.0 - k)]
    return _rgb_is_light(rgb, color_threshold)


def _light_from_operands(operator: str, operands, color_threshold: float) -> Optional[bool]:
    """依据颜色算子返回浅色判定；无法判定时返回 None（保持原状态）。"""
    if operator in ("sc", "SC", "scn", "SCN"):
        numbers = [value for value in (_num(item) for item in operands) if value is not None]
        if len(numbers) == 1:
            return _gray_is_light(numbers[0], color_threshold)
        if len(numbers) == 3:
            return _rgb_is_light(numbers, color_threshold)
        if len(numbers) == 4:
            return _cmyk_is_light(numbers, color_threshold)
        return None
    if not operands:
        return None
    if operator in ("g", "G"):
        return _gray_is_light(_num(operands[0]), color_threshold)
    if operator in ("rg", "RG"):
        numbers = [_num(item) for item in operands[:3]]
        if len(numbers) == 3 and all(value is not None for value in numbers):
            return _rgb_is_light(numbers, color_threshold)
        return None
    if operator in ("k", "K"):
        numbers = [_num(item) for item in operands[:4]]
        if len(numbers) == 4 and all(value is not None for value in numbers):
            return _cmyk_is_light(numbers, color_threshold)
        return None
    return None


def _tilt_from_matrix(operands, tilt_threshold: float) -> Optional[bool]:
    """cm/Tm 的 b、c 分量是否超阈值；无法判定时返回 None。"""
    if len(operands) < 3:
        return None
    b_value = _num(operands[1])
    c_value = _num(operands[2])
    if b_value is None or c_value is None:
        return None
    return abs(b_value) > tilt_threshold or abs(c_value) > tilt_threshold


def _filter_commands(
    commands: Iterable,
    tilt_threshold: float,
    color_threshold: float,
) -> Tuple[List, int, int]:
    """过滤单个内容流，返回 (保留的命令, 删除的文本算子数, 文本算子总数)。"""
    light = False
    tilted = False
    stack: List[Tuple[bool, bool]] = []
    kept: List = []
    removed = 0
    total_text = 0

    for item in commands:
        if isinstance(item, (tuple, list)):
            if len(item) < 2:
                continue
            operands, operator = item[0], item[1]
        else:
            operands = getattr(item, "operands", None)
            operator = getattr(item, "operator", None)
            if operator is None:
                continue
        op = str(operator)

        if op == "q":
            stack.append((light, tilted))
            kept.append(item)
            continue
        if op == "Q":
            if stack:
                light, tilted = stack.pop()
            kept.append(item)
            continue

        if op in COLOR_OPERATORS:
            result = _light_from_operands(op, operands, color_threshold)
            if result is not None:
                light = result
            kept.append(item)
            continue

        if op in ("cm", "Tm"):
            result = _tilt_from_matrix(operands, tilt_threshold)
            if result is not None:
                tilted = result
            kept.append(item)
            continue

        if op in TEXT_OPERATORS:
            total_text += 1
            if tilted and light:
                removed += 1
                continue
            kept.append(item)
            continue

        kept.append(item)

    return kept, removed, total_text


def _stream_parts(page) -> List:
    """取页面内容流的各个部分（可能是单个 Stream，也可能是 Array）。"""
    contents = page.get("/Contents")
    if contents is None:
        return []
    if isinstance(contents, pikepdf.Array):
        return [item for item in contents if item is not None]
    return [contents]


def _parse_stream(pdf, stream_obj) -> List:
    return pikepdf.parse_content_stream(stream_obj)


def _replace_stream(pdf, stream_obj, counters: Dict[str, int],
                    tilt_threshold: float, color_threshold: float) -> None:
    """过滤单个内容流并用过滤结果覆盖它。"""
    try:
        commands = _parse_stream(pdf, stream_obj)
    except Exception as exc:  # noqa: BLE001 - 解析失败时保持原样
        LOGGER.debug("内容流解析失败，已跳过: %s", exc)
        return
    kept, removed, total = _filter_commands(commands, tilt_threshold, color_threshold)
    counters["total"] += total
    if removed == 0:
        return
    data = pikepdf.unparse_content_stream(kept)
    if not isinstance(data, bytes):
        data = bytes(data)
    stream_obj.write(data)
    counters["removed"] += removed
    LOGGER.debug("内容流裁剪：删除 %d / %d 个文本算子", removed, total)


def _is_stream(obj) -> bool:
    try:
        return obj.stream_dict is not None
    except Exception:  # noqa: BLE001
        return False


def _obj_key(obj) -> Tuple[int, int]:
    try:
        objgen = obj.objgen
        return (int(objgen[0]), int(objgen[1]))
    except Exception:  # noqa: BLE001 - 非间接对象时退化为地址
        return (id(obj), 0)


def _iter_form_xobjects(obj) -> List:
    """列出对象 /Resources /XObject 中所有 /Subtype /Form 的 XObject。"""
    result = []
    try:
        resources = obj.get("/Resources")
    except (KeyError, AttributeError):
        return result
    if resources is None:
        return result
    try:
        xobjects = resources.get("/XObject")
    except (KeyError, AttributeError):
        return result
    if xobjects is None:
        return result
    try:
        names = list(xobjects.keys())
    except (KeyError, AttributeError):
        return result
    for name in names:
        try:
            target = xobjects[name]
        except (KeyError, AttributeError):
            continue
        try:
            subtype = str(target.get("/Subtype"))
        except (KeyError, AttributeError):
            continue
        if subtype == "/Form" and _is_stream(target):
            result.append(target)
    return result


def _process_xobjects(pdf, container, counters: Dict[str, int], depth: int,
                      seen: set, tilt_threshold: float, color_threshold: float) -> None:
    """递归处理 Form XObject 内的内容流（水印常被封装在此）。"""
    if depth > MAX_XOBJECT_DEPTH:
        return
    for target in _iter_form_xobjects(container):
        key = _obj_key(target)
        if key in seen:
            continue
        seen.add(key)
        _replace_stream(pdf, target, counters, tilt_threshold, color_threshold)
        _process_xobjects(pdf, target, counters, depth + 1, seen,
                          tilt_threshold, color_threshold)


def _open_document(path: str, password: Optional[str]):
    if password:
        return pikepdf.Pdf.open(path, password=password)
    return pikepdf.Pdf.open(path)


def remove_watermark(
    src: str,
    dst: Optional[str] = None,
    *,
    tilt_threshold: float = DEFAULT_TILT_THRESHOLD,
    color_threshold: float = DEFAULT_COLOR_THRESHOLD,
    overwrite: bool = False,
    password: Optional[str] = None,
    process_xobjects: bool = True,
    copy_if_clean: bool = False,
    progress: Optional[Callable[[int, int], None]] = None,
    cancel: Optional[Callable[[], bool]] = None,
) -> RemoveResult:
    """去掉 PDF 中「倾斜 + 浅色」的文字水印。

    参数
    ----
    src: 源 PDF 路径。
    dst: 输出路径；None 表示覆盖 src（配合 overwrite=True）或由调用方决定。
    overwrite: True 允许输出路径与源文件相同（先写临时文件再原子替换）。
    copy_if_clean: 没有水印时是否仍写出文件（默认 False：返回 CLEAN 且不落盘）。
    progress: 进度回调 (已处理页数, 总页数)。
    cancel: 返回 True 时中断并返回 STATUS_CANCELLED。
    """
    if not src or not os.path.isfile(src):
        return RemoveResult(STATUS_FAILED, message="文件不存在: %s" % src)

    src_abs = os.path.abspath(src)
    target_abs = os.path.abspath(dst) if dst else src_abs

    if not overwrite and src_abs == target_abs:
        return RemoveResult(STATUS_FAILED, message="未覆盖模式时输出路径不能与源文件相同")

    try:
        pdf = _open_document(src_abs, password)
    except pikepdf.PasswordError:
        return RemoveResult(STATUS_FAILED, message="PDF 已加密，需要密码")
    except Exception as exc:  # noqa: BLE001
        return RemoveResult(STATUS_FAILED, message="无法打开 PDF: %s" % exc)

    counters: Dict[str, int] = {"removed": 0, "total": 0}
    seen: set = set()

    with pdf:
        try:
            total_pages = len(pdf.pages)
            for index, page in enumerate(pdf.pages):
                if cancel is not None and cancel():
                    return RemoveResult(STATUS_CANCELLED, message="用户取消")
                for part in _stream_parts(page):
                    _replace_stream(pdf, part, counters, tilt_threshold, color_threshold)
                if process_xobjects:
                    _process_xobjects(pdf, page, counters, 1, seen,
                                      tilt_threshold, color_threshold)
                if progress is not None:
                    progress(index + 1, total_pages)
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("处理页面时出错")
            return RemoveResult(STATUS_FAILED, message="处理失败: %s" % exc)

        pages = len(pdf.pages)
        removed = counters["removed"]
        total_text = counters["total"]

        if removed == 0 and not copy_if_clean:
            return RemoveResult(STATUS_CLEAN, removed=0, pages=pages, remaining=total_text,
                                message="未检测到符合特征的水印，已跳过")

        directory = os.path.dirname(target_abs) or "."
        try:
            os.makedirs(directory, exist_ok=True)
            handle = tempfile.NamedTemporaryFile(
                prefix="." + os.path.basename(target_abs) + ".",
                suffix=".part",
                dir=directory,
                delete=False,
            )
            tmp_path = handle.name
            handle.close()
        except OSError as exc:
            return RemoveResult(STATUS_FAILED, message="无法创建临时文件: %s" % exc)

        try:
            pdf.save(tmp_path)
            try:
                mode = os.stat(src_abs).st_mode & 0o777
                os.chmod(tmp_path, mode)
            except OSError:
                pass
            os.replace(tmp_path, target_abs)
        except Exception as exc:  # noqa: BLE001
            LOGGER.exception("保存输出失败")
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            return RemoveResult(STATUS_FAILED, message="保存失败: %s" % exc)

    if removed == 0:
        return RemoveResult(STATUS_CLEAN, pages=pages, remaining=total_text,
                            output_path=target_abs, message="未发现水印，已复制原文件")

    return RemoveResult(STATUS_REMOVED, removed=removed, pages=pages,
                        remaining=max(total_text - removed, 0),
                        output_path=target_abs,
                        message="已删除 %d 处水印文字" % removed)


def scan_watermark(
    path: str,
    *,
    tilt_threshold: float = DEFAULT_TILT_THRESHOLD,
    color_threshold: float = DEFAULT_COLOR_THRESHOLD,
    password: Optional[str] = None,
    process_xobjects: bool = True,
) -> Dict[str, int]:
    """只统计不落盘：返回 pages / watermark_text / total_text。"""
    try:
        pdf = _open_document(path, password)
    except Exception as exc:  # noqa: BLE001
        LOGGER.warning("扫描失败: %s", exc)
        return {"pages": 0, "watermark_text": 0, "total_text": 0}

    counters: Dict[str, int] = {"watermark_text": 0, "total_text": 0}
    seen: set = set()
    with pdf:
        try:
            for page in pdf.pages:
                for part in _stream_parts(page):
                    try:
                        commands = _parse_stream(pdf, part)
                    except Exception:  # noqa: BLE001
                        continue
                    _, removed, total = _filter_commands(commands, tilt_threshold, color_threshold)
                    counters["watermark_text"] += removed
                    counters["total_text"] += total
                if process_xobjects:
                    for target in _iter_form_xobjects(page):
                        key = _obj_key(target)
                        if key in seen:
                            continue
                        seen.add(key)
                        try:
                            commands = _parse_stream(pdf, target)
                        except Exception:  # noqa: BLE001
                            continue
                        _, removed, total = _filter_commands(commands, tilt_threshold, color_threshold)
                        counters["watermark_text"] += removed
                        counters["total_text"] += total
        except Exception:  # noqa: BLE001
            LOGGER.exception("扫描页面失败")

    counters["pages"] = len(pdf.pages)
    return counters
