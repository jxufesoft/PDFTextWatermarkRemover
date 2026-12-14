"""core.watermark 的单元测试。"""
import os
import re

import pikepdf
import pytest

from app.core.watermark import (
    STATUS_CLEAN,
    STATUS_REMOVED,
    remove_watermark,
    scan_watermark,
)


def _text_of(path):
    with pikepdf.open(path) as pdf:
        page = pdf.pages[0]
        raw = pikepdf.unparse_content_stream(pikepdf.parse_content_stream(page))
    # unparse 会把字符串写成十六进制 <...>，这里还原成可读文本
    text = raw.decode("latin-1")

    def repl(match):
        try:
            return bytes.fromhex(match.group(1)).decode("latin-1")
        except ValueError:
            return match.group(0)

    return re.sub(r"<([0-9a-fA-F]+)>", repl, text)


def test_removes_tilted_light_text(watermarked_pdf, tmp_path):
    dst = str(tmp_path / "out.pdf")
    result = remove_watermark(watermarked_pdf, dst)
    assert result.status == STATUS_REMOVED
    assert result.removed == 2
    assert result.pages == 2
    assert result.remaining == 2
    assert os.path.exists(dst)
    assert "WM-TEXT" not in _text_of(dst)
    assert "Body line one" in _text_of(dst)


def test_clean_pdf_not_written(clean_pdf, tmp_path):
    dst = str(tmp_path / "out.pdf")
    result = remove_watermark(clean_pdf, dst)
    assert result.status == STATUS_CLEAN
    assert result.removed == 0
    assert not os.path.exists(dst)


def test_clean_pdf_copied_when_requested(clean_pdf, tmp_path):
    dst = str(tmp_path / "out.pdf")
    result = remove_watermark(clean_pdf, dst, copy_if_clean=True)
    assert result.status == STATUS_CLEAN
    assert os.path.exists(dst)


def test_high_tilt_threshold_keeps_watermark(watermarked_pdf, tmp_path):
    dst = str(tmp_path / "out.pdf")
    result = remove_watermark(watermarked_pdf, dst, tilt_threshold=0.95)
    assert result.removed == 0

def test_high_color_threshold_keeps_watermark(watermarked_pdf, tmp_path):
    dst = str(tmp_path / "out.pdf")
    result = remove_watermark(watermarked_pdf, dst, color_threshold=0.95)
    assert result.removed == 0


def test_scan_counts(watermarked_pdf, clean_pdf):
    info = scan_watermark(watermarked_pdf)
    assert info["pages"] == 2
    assert info["watermark_text"] == 2
    assert info["total_text"] == 4
    info2 = scan_watermark(clean_pdf)
    assert info2["watermark_text"] == 0


def test_missing_file_reports_failure(tmp_path):
    result = remove_watermark(str(tmp_path / "nope.pdf"), str(tmp_path / "o.pdf"))
    assert not result.ok
    assert result.message


def test_overwrite_in_place(watermarked_pdf):
    result = remove_watermark(watermarked_pdf, overwrite=True)
    assert result.status == STATUS_REMOVED
    assert "WM-TEXT" not in _text_of(watermarked_pdf)


def test_progress_callback(watermarked_pdf, tmp_path):
    seen = []
    remove_watermark(
        watermarked_pdf,
        str(tmp_path / "out.pdf"),
        progress=lambda cur, total: seen.append((cur, total)),
    )
    assert seen and seen[-1][0] == seen[-1][1] == 2
