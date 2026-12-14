"""core.batch 的单元测试。"""
import os

from app.core.batch import BatchOptions, BatchRunner
from app.core.watermark import STATUS_CLEAN, STATUS_REMOVED


def _run(inputs, **kw):
    options = BatchOptions(**kw)
    events = []
    runner = BatchRunner(options)
    summary = runner.run(inputs, on_event=lambda e, p: events.append(e))
    return summary, events


def test_custom_output_dir(mixed_dir, tmp_path):
    out = tmp_path / "out"
    summary, events = _run([mixed_dir], output_mode="custom", output_dir=str(out))
    assert summary.total == 2
    assert summary.watermarked == 1
    assert summary.clean == 1
    assert summary.failed == 0
    files = sorted(os.listdir(str(out)))
    assert len(files) == 1 and files[0].endswith("_无水印.pdf")
    assert "summary" in events


def test_source_output_default(mixed_dir):
    summary, _ = _run([mixed_dir], output_mode="source")
    assert summary.watermarked == 1
    produced = os.path.join(mixed_dir, "a_无水印.pdf")
    assert os.path.exists(produced)


def test_cancel_stops_processing(mixed_dir, tmp_path):
    options = BatchOptions(output_mode="custom", output_dir=str(tmp_path / "o"))
    runner = BatchRunner(options)
    summary = runner.run([mixed_dir], on_event=None, cancel=lambda: True)
    assert summary.cancelled >= 1 or summary.processed == 0


def test_empty_inputs():
    summary, _ = _run([])
    assert summary.total == 0
