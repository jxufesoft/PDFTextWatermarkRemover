"""CLI 端到端测试。"""
import os

from app.cli import main


def test_cli_removes_and_reports(watermarked_pdf, tmp_path):
    out = tmp_path / "out"
    code = main([watermarked_pdf, "-o", str(out)])
    assert code == 0
    files = os.listdir(str(out))
    assert len(files) == 1 and files[0].endswith("_无水印.pdf")


def test_cli_dry_run(watermarked_pdf, capsys):
    code = main([watermarked_pdf, "--dry-run"])
    assert code == 0
    out = capsys.readouterr().out
    assert "水印文字" in out


def test_cli_missing_file(tmp_path):
    code = main([str(tmp_path / "missing.pdf"), "-o", str(tmp_path)])
    assert code in (1, 2)
