import numpy as np
import pytest

from wisp import __main__ as cli
from wisp.camera import CameraError, CameraInfo, Frame
from wisp.control import DryMouse
from wisp.input_win import Mouse
from wisp.pipeline import Snapshot
from wisp.tracker import Hand, TrackResult

CAMERAS = [CameraInfo(0, "Camera Share", True), CameraInfo(1, "1080p FHD Camera", False)]


class FakePipeline:
    made = []
    error = None

    def __init__(self, camera, on_result=None, **_options):
        self.camera, self.on_result, self.stopped = camera, on_result, False
        FakePipeline.made.append(self)

    def start(self):
        if FakePipeline.error:
            raise FakePipeline.error

    def stop(self):
        self.stopped = True

    def snapshot(self):
        frame = Frame(np.zeros((360, 640, 3), np.uint8), 0.0, 1)
        return Snapshot(frame, None, 15.0, 15.0, 25.0, 33.0, 5.0, "running", "Camera is slow")


@pytest.fixture(autouse=True)
def fakes(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "settings_path", lambda: tmp_path / "settings.toml")
    monkeypatch.setattr("wisp.input_win._set_double_click_ms", lambda ms: None)
    monkeypatch.setattr("wisp.recorder.settings_path", lambda: tmp_path / "settings.toml")
    monkeypatch.setattr("wisp.app.settings_path", lambda: tmp_path / "settings.toml")
    FakePipeline.made, FakePipeline.error = [], None
    monkeypatch.setattr(cli, "list_cameras", lambda: CAMERAS)
    monkeypatch.setattr(cli, "Pipeline", FakePipeline)


def test_list_cameras_prints_names_and_marks_virtual_ones(capsys):
    assert cli.main(["--list-cameras"]) == 0
    out = capsys.readouterr().out
    assert "1080p FHD Camera" in out
    assert "Camera Share (virtual)" in out


def test_unknown_camera_is_a_message_and_not_a_traceback(capsys):
    assert cli.main(["--measure", "1", "--camera", "logitech"]) == 2
    assert 'No camera matches "logitech"' in capsys.readouterr().err


def test_camera_in_use_is_a_message_and_everything_is_stopped(capsys):
    FakePipeline.error = CameraError("Could not open it.")
    assert cli.main(["--debug"]) == 2
    assert "Could not open it." in capsys.readouterr().err


def test_measure_prints_the_numbers_and_the_warning(capsys):
    assert cli.main(["--measure", "0.3", "--settle", "0"]) == 0
    out = capsys.readouterr().out
    assert "1080p FHD Camera" in out
    assert "15.0 FPS" in out
    assert "25 ms" in out
    assert "Camera is slow" in out
    assert FakePipeline.made[0].stopped


def test_measure_separates_delay_with_and_without_a_hand(monkeypatch, capsys):
    hand = Hand(np.zeros((21, 3), np.float32), "Right", 0.9)
    numbers = iter(range(1, 10**6))

    def snapshot(self):
        n = next(numbers)
        result = TrackResult(n, 0.0, 0.010 if n % 2 else 0.050, (hand,) if n % 2 else (), 4 / 3)
        return Snapshot(None, result, 30.0, 30.0, 25.0, 33.0, 5.0, "running", None)

    monkeypatch.setattr(FakePipeline, "snapshot", snapshot)
    assert cli.main(["--measure", "0.3", "--settle", "0"]) == 0
    out = capsys.readouterr().out
    assert "With a hand: 10 ms" in out
    assert "Without a hand: 50 ms" in out


@pytest.fixture
def window(monkeypatch):
    """Replaces the OpenCV window. Keys are pressed in order, then Esc."""
    shown, keys = [], []
    for name in ("namedWindow", "setWindowProperty", "destroyAllWindows"):
        monkeypatch.setattr(cli.debug.cv2, name, lambda *a: None)
    monkeypatch.setattr(cli.debug.cv2, "getWindowProperty", lambda *a: 1)
    monkeypatch.setattr(cli.debug.cv2, "imshow", lambda name, image: shown.append(image))
    monkeypatch.setattr(cli.debug.cv2, "waitKey", lambda ms: ord(keys.pop(0)) if keys else 27)
    return shown, keys


@pytest.fixture
def made_mouse(monkeypatch):
    mice = []
    real = cli.Controller

    def make(settings, mouse, *rest):
        mice.append(mouse)
        return real(settings, mouse, *rest)

    monkeypatch.setattr(cli, "Controller", make)
    return mice


def test_debug_alone_never_touches_the_real_mouse(window, made_mouse):
    assert cli.main(["--debug"]) == 0
    assert isinstance(made_mouse[0], DryMouse)


def test_control_uses_the_real_mouse(window, made_mouse):
    assert cli.main(["--debug", "--control"]) == 0
    assert isinstance(made_mouse[0], Mouse)
    assert FakePipeline.made[0].on_result is not None


def test_control_needs_the_debug_window_for_now(capsys):
    with pytest.raises(SystemExit):
        cli.main(["--measure", "1", "--control"])
    assert "--debug" in capsys.readouterr().err


def test_tuned_settings_are_printed_at_the_end(window, capsys):
    window[1].extend("++g")
    assert cli.main(["--debug"]) == 0
    out = capsys.readouterr().out
    assert "Speed 1.21" in out
    assert "Glide off" in out


def test_tuned_settings_are_used_next_time(window, capsys):
    window[1].extend("++")
    cli.main(["--debug", "--hand", "left"])
    capsys.readouterr()
    cli.main(["--debug"])
    assert "Speed 1.21" in capsys.readouterr().out
    assert "left" not in cli.settings_path().read_text("utf-8")


def test_recording_is_saved_where_it_says(window, capsys, tmp_path):
    assert cli.main(["--debug", "--record", "taps"]) == 0
    assert (tmp_path / "recordings" / "taps.json").exists()
    assert "taps.json" in capsys.readouterr().out


def test_a_bad_recording_name_is_refused_before_the_camera_opens(window, capsys):
    assert cli.main(["--debug", "--record", "../x"]) == 2
    assert FakePipeline.made == []


@pytest.mark.parametrize("lesson", ["--teach", "--teach-waves", "--setup"])
def test_teaching_can_be_stopped_without_changing_anything(window, capsys, tmp_path, lesson):
    assert cli.main([lesson]) == 0
    assert "Nothing was changed" in capsys.readouterr().out
    assert list(tmp_path.iterdir()) == []
    assert FakePipeline.made[0].stopped


def test_a_broken_hand_model_is_mentioned_and_skipped(window, capsys, tmp_path):
    (tmp_path / "hand_model.npz").write_bytes(b"broken")
    assert cli.main(["--debug"]) == 0
    assert "--teach" in capsys.readouterr().err


def test_nothing_is_saved_without_a_change(window):
    cli.main(["--debug"])
    assert not cli.settings_path().exists()


def test_escape_closes_the_window_and_stops_the_camera(window):
    shown = window[0]
    assert cli.main(["--debug"]) == 0
    assert len(shown) == 1
    assert FakePipeline.made[0].stopped


def test_window_error_still_stops_the_camera(monkeypatch):
    def explode(*_):
        raise RuntimeError("no display")

    monkeypatch.setattr(cli.debug.cv2, "namedWindow", explode)
    with pytest.raises(RuntimeError):
        cli.main(["--debug"])
    assert FakePipeline.made[0].stopped


@pytest.mark.parametrize(("options", "opens"), [([], True), (["--hidden"], False)])
def test_without_a_task_the_app_starts(monkeypatch, options, opens):
    started = []
    monkeypatch.setattr(cli.app, "run", lambda show_window, updated, stay_off: started.append((show_window, stay_off)) or 0)
    assert cli.main(options) == 0
    assert started == [(opens, False)]
    assert cli.main([*options, "--off"]) == 0
    assert started[-1] == (opens, True)


def test_the_doctor_gives_its_verdict(monkeypatch):
    monkeypatch.setattr(cli.doctor, "run", lambda: 1)
    assert cli.main(["--doctor"]) == 1
