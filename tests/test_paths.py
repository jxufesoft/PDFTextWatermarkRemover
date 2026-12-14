"""core.paths 的单元测试。"""
import os

from app.core import paths


def test_sanitize_name_strips_illegal_chars():
    assert paths.sanitize_name('a/b:c*?"<>|.pdf') == "a_b_c______.pdf"


def test_truncate_utf8_keeps_byte_limit():
    text = "中" * 200
    out = paths.truncate_utf8(text, 240)
    assert len(out.encode("utf-8")) <= 240
    assert out.startswith("中")


def test_build_output_name():
    assert paths.build_output_name("合同", "_无水印") == "合同_无水印.pdf"
    assert paths.build_output_name("合同.pdf", "") == "合同.pdf"


def test_unique_path(tmp_path):
    first = tmp_path / "x.pdf"
    first.write_text("a", encoding="utf-8")
    second = paths.unique_path(str(first))
    assert second != str(first)
    assert second.endswith("(1).pdf")


def test_expand_inputs_filters_non_pdf(mixed_dir):
    found = paths.expand_inputs([mixed_dir])
    names = sorted(os.path.basename(p) for p in found)
    assert names == ["a.pdf", "b.pdf"]


def test_format_size():
    assert paths.format_size(0) == "0 B"
    assert paths.format_size(1536).endswith("KB")
