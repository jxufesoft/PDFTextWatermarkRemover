"""测试公共夹具：用 pikepdf 现场生成带/不带水印的 PDF。"""
import pikepdf
import pytest

WATERMARK_CM = b"q\n0.39216 0.39216 0.39216 rg\nBT\n/F1 12 Tf\n0.86603 0.5 -0.5 0.86603 120 260 Tm\n(WM-TEXT) Tj\nET\nQ\n"
BODY = b"q\n0 0 0 rg\nBT\n/F1 12 Tf\n1 0 0 1 60 700 Tm\n(Body line one) Tj\nET\nQ\n"


def _build(path, streams):
    pdf = pikepdf.new()
    for content in streams:
        page = pdf.add_blank_page(page_size=(595.0, 842.0))
        page.Contents = pdf.make_stream(content)
    pdf.save(str(path))
    pdf.close()
    return str(path)


@pytest.fixture
def watermarked_pdf(tmp_path):
    return _build(tmp_path / "wm.pdf", [WATERMARK_CM + BODY, WATERMARK_CM + BODY])


@pytest.fixture
def clean_pdf(tmp_path):
    return _build(tmp_path / "clean.pdf", [BODY, BODY])


@pytest.fixture
def mixed_dir(tmp_path):
    d = tmp_path / "in"
    d.mkdir()
    _build(d / "a.pdf", [WATERMARK_CM + BODY])
    _build(d / "b.pdf", [BODY])
    (d / "note.txt").write_text("not a pdf", encoding="utf-8")
    return str(d)
