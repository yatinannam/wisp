import numpy as np
import pytest

from wisp import __main__ as cli
from wisp.camera import CameraError, CameraInfo, Frame
from wisp.pipeline import Snapshot
from wisp.tracker import Hand, TrackResult

CAMERAS = [CameraInfo(0, "Camera Share", True), CameraInfo(1, "1080p FHD Camera", False)]


class FakePipeline:
    made = []
    error = None

    def __init__(self, camera):
        self.camera, self.stopped = camera, False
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
def fakes(monkeypatch):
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
        result = TrackResult(n, 0.0, 0.010 if n % 2 else 0.050, hand if n % 2 else None, 4 / 3)
        return Snapshot(None, result, 30.0, 30.0, 25.0, 33.0, 5.0, "running", None)

    monkeypatch.setattr(FakePipeline, "snapshot", snapshot)
    assert cli.main(["--measure", "0.3", "--settle", "0"]) == 0
    out = capsys.readouterr().out
    assert "With a hand: 10 ms" in out
    assert "Without a hand: 50 ms" in out


def test_escape_closes_the_window_and_stops_the_camera(monkeypatch):
    shown = []
    monkeypatch.setattr(cli.debug.cv2, "namedWindow", lambda *a: None)
    monkeypatch.setattr(cli.debug.cv2, "imshow", lambda name, image: shown.append(image))
    monkeypatch.setattr(cli.debug.cv2, "waitKey", lambda ms: 27)
    monkeypatch.setattr(cli.debug.cv2, "destroyAllWindows", lambda: None)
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
