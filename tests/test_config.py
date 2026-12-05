import json

from vibe_talking.config import Config, load_config


def test_defaults():
    cfg = load_config(None)
    assert (cfg.model_size, cfg.device, cfg.compute_type) == ("auto", "cuda", "auto")
    assert "f9" in cfg.hotkeys
    assert cfg.sample_rate == 16000


def test_load_json(tmp_path):
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"model_size": "small", "hotkeys": ["right alt"]}),
                 encoding="utf-8")
    cfg = load_config(str(p))
    assert cfg.model_size == "small"
    assert cfg.hotkeys == ["right alt"]
    assert cfg.sample_rate == 16000  # 未指定的字段保持默认


def test_unknown_keys_ignored():
    cfg = Config.from_dict({"model_size": "base", "not_a_field": 1})
    assert cfg.model_size == "base"


def test_missing_file_returns_defaults(tmp_path):
    cfg = load_config(str(tmp_path / "nope.json"))
    assert cfg == Config()
