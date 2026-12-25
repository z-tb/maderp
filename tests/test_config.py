"""Settings file: defaults, validation, legacy fallback, and merging between windows."""

import json


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data) if not isinstance(data, str) else data)


def test_defaults_when_no_file(maderp, config_dir):
    assert maderp.load_config() == maderp.DEFAULT_CONFIG


def test_valid_values_are_loaded(maderp, config_dir):
    write(config_dir / "new" / "config.json", {
        "font": "Sans 12", "theme": "dark", "line_numbers": True, "sync_scroll": False,
        "view_mode": "split-h",
        "window": {"width": 800, "height": 600, "x": 10, "y": 20, "maximized": True},
    })
    cfg = maderp.load_config()
    assert cfg["font"] == "Sans 12"
    assert cfg["theme"] == "dark"
    assert cfg["line_numbers"] is True
    assert cfg["sync_scroll"] is False
    assert cfg["view_mode"] == "split-h"
    assert cfg["window"] == {"width": 800, "height": 600, "x": 10, "y": 20, "maximized": True}


def test_bad_values_fall_back_to_defaults(maderp, config_dir):
    write(config_dir / "new" / "config.json", {
        "font": "", "theme": "purple", "line_numbers": "yes", "sync_scroll": 1,
        "view_mode": "sideways", "window": {"width": "wide", "x": True, "maximized": "no"},
    })
    cfg = maderp.load_config()
    assert cfg["font"] == maderp.DEFAULT_CONFIG["font"]
    assert cfg["theme"] == "system"
    assert cfg["line_numbers"] is False
    assert cfg["sync_scroll"] is True
    assert cfg["view_mode"] == "markdown"
    assert cfg["window"] == {}


def test_corrupt_file_gives_defaults(maderp, config_dir):
    write(config_dir / "new" / "config.json", "{not json")
    assert maderp.load_config() == maderp.DEFAULT_CONFIG


def test_legacy_file_is_used_when_new_one_is_missing(maderp, config_dir):
    write(config_dir / "old" / "config.json", {"theme": "light"})
    assert maderp.load_config()["theme"] == "light"


def test_new_file_wins_over_legacy(maderp, config_dir):
    write(config_dir / "old" / "config.json", {"theme": "light"})
    write(config_dir / "new" / "config.json", {"theme": "dark"})
    assert maderp.load_config()["theme"] == "dark"


def test_save_setting_does_not_clobber_other_windows(maderp, config_dir):
    # Two windows load the same settings, then each changes a different one.
    win_a = maderp.load_config()
    win_b = maderp.load_config()
    win_a["theme"] = "dark"
    maderp.save_setting(win_a, "theme")
    win_b["line_numbers"] = True
    maderp.save_setting(win_b, "line_numbers")
    saved = json.loads((config_dir / "new" / "config.json").read_text())
    assert saved["theme"] == "dark"
    assert saved["line_numbers"] is True
