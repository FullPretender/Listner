import json

from listner.config import Config


def test_defaults_roundtrip(tmp_path):
    path = tmp_path / "cfg" / "config.json"
    cfg = Config()
    cfg.hotkey_mode = "hold"
    cfg.input_device = "Some Mic"
    cfg.save(path)
    loaded = Config.load(path)
    assert loaded.hotkey_mode == "hold"
    assert loaded.input_device == "Some Mic"
    assert loaded.model == "small"


def test_missing_file_gives_defaults(tmp_path):
    cfg = Config.load(tmp_path / "nope.json")
    assert cfg.hotkey == "ctrl+alt+space"
    assert cfg.hotkey_mode == "toggle"


def test_corrupt_file_gives_defaults(tmp_path):
    path = tmp_path / "config.json"
    path.write_text("{not json", encoding="utf-8")
    assert Config.load(path).hotkey_mode == "toggle"


def test_unknown_keys_ignored_and_invalid_mode_fixed(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"hotkey_mode": "weird", "bogus": 1, "beam_size": 0}))
    cfg = Config.load(path)
    assert cfg.hotkey_mode == "toggle"
    assert cfg.beam_size == 1
    assert not hasattr(cfg, "bogus")
