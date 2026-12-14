"""core.settings 的单元测试。"""
import json

from app.core.settings import Settings


def test_roundtrip(tmp_path):
    path = str(tmp_path / "settings.json")
    s = Settings(output_mode="custom", output_dir=str(tmp_path), suffix="_wm",
                 overwrite=True, tilt_threshold=0.4, color_threshold=0.3)
    s.normalize()
    assert s.save(path)
    loaded = Settings.load(path)
    assert loaded.output_mode == "custom"
    assert loaded.overwrite is True
    assert loaded.tilt_threshold == 0.4


def test_normalize_clamps_and_fixes():
    s = Settings(output_mode="bogus", output_dir="/no/such/dir", suffix="",
                 tilt_threshold=5, color_threshold=-1, log_keep_days=0)
    s.normalize()
    assert s.output_mode == "source"
    assert s.output_dir == ""
    assert s.suffix == "_无水印"
    assert 0.0 < s.tilt_threshold < 1.0
    assert 0.0 < s.color_threshold < 1.0
    assert s.log_keep_days >= 1


def test_load_missing_returns_defaults(tmp_path):
    s = Settings.load(str(tmp_path / "none.json"))
    assert s.output_mode == "source"
    assert s.suffix == "_无水印"


def test_load_corrupt_returns_defaults(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    s = Settings.load(str(p))
    assert isinstance(s, Settings)
