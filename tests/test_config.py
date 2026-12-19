from dataclasses import replace

from wisp.config import Settings, load, save


def test_settings_survive_saving(tmp_path):
    path = tmp_path / "new folder" / "settings.toml"
    tuned = Settings(speed=1.46, glide=False, anchor="knuckle", hand="left")
    save(tuned, path)
    assert load(path) == (tuned, [])


def test_only_changes_are_saved_so_better_defaults_still_arrive(tmp_path):
    path = tmp_path / "settings.toml"
    save(Settings(speed=2.0), path)
    text = path.read_text("utf-8")
    assert "speed" in text
    assert "min_cutoff" not in text


def test_no_file_means_defaults(tmp_path):
    assert load(tmp_path / "missing.toml") == (Settings(), [])


def test_bad_values_are_skipped_and_named(tmp_path):
    path = tmp_path / "settings.toml"
    path.write_text('speed = "fast"\nhand = "middle"\nglide = 3\nmin_cutoff = -1\nbananas = 2\narm_ms = 50\n', "utf-8")
    settings, problems = load(path)
    assert settings == replace(Settings(), arm_ms=50)
    assert len(problems) == 5
    for name in ("speed", "hand", "glide", "min_cutoff", "bananas"):
        assert any(name in p for p in problems)


def test_a_broken_file_does_not_stop_wisp(tmp_path):
    path = tmp_path / "settings.toml"
    path.write_text("speed = = 2", "utf-8")
    settings, problems = load(path)
    assert settings == Settings()
    assert len(problems) == 1


def test_whole_numbers_are_fine_for_decimal_settings(tmp_path):
    path = tmp_path / "settings.toml"
    path.write_text("speed = 2\n", "utf-8")
    assert load(path)[0].speed == 2


def test_pinch_limits_must_leave_a_gap(tmp_path):
    path = tmp_path / "settings.toml"
    path.write_text("pinch_close = 0.5\n", "utf-8")
    settings, problems = load(path)
    assert settings.pinch_close < settings.pinch_open
    assert problems
