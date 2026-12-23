import threading
import time

import cv2
import numpy as np
import pytest

from wisp.camera import Camera, CameraError, CameraInfo, choose_camera

REAL = CameraInfo(1, "1080p FHD Camera", is_virtual=False)
VIRTUAL = CameraInfo(0, "Camera Share", is_virtual=True)


class FakeCapture:
    """Stands in for cv2.VideoCapture. `good` frames are followed by failures."""

    def __init__(self, good=10**9, delay=0.002):
        self.good, self.delay, self.reads, self.released = good, delay, 0, 0

    def read(self):
        time.sleep(self.delay)
        if self.reads >= self.good:
            return False, None
        self.reads += 1
        return True, np.full((4, 4, 3), self.reads % 256, np.uint8)

    def release(self):
        self.released += 1


def wait_for(condition, timeout=3.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.005)
    return False


@pytest.fixture
def make_camera():
    cameras = []

    def make(*captures, **options):
        queue = list(captures)
        camera = Camera(REAL, opener=lambda *_: queue.pop(0) if queue else None, retry_s=0.01, find=lambda: [REAL], **options)
        cameras.append(camera)
        return camera

    yield make
    for camera in cameras:
        camera.stop()


def test_real_camera_beats_a_virtual_one_listed_first():
    assert choose_camera([VIRTUAL, REAL], None) is REAL


def test_virtual_camera_is_used_when_it_is_the_only_one():
    assert choose_camera([VIRTUAL], None) is VIRTUAL


def test_camera_is_found_by_part_of_its_name_in_any_case():
    assert choose_camera([VIRTUAL, REAL], "camera share") is VIRTUAL
    assert choose_camera([VIRTUAL, REAL], "fhd") is REAL


def test_unknown_name_lists_what_is_available():
    with pytest.raises(CameraError, match="1080p FHD Camera"):
        choose_camera([VIRTUAL, REAL], "logitech")


def test_no_cameras_is_a_clear_error():
    with pytest.raises(CameraError, match="No camera"):
        choose_camera([], None)


def test_only_the_newest_frame_is_returned(make_camera):
    camera = make_camera(FakeCapture())
    camera.start()
    first = camera.next_frame(after=0, timeout=1)
    time.sleep(0.1)
    later = camera.next_frame(after=first.number, timeout=1)
    assert later.number > first.number + 5
    assert later.captured_at > first.captured_at


def test_fps_follows_the_frames_that_arrive(make_camera):
    camera = make_camera(FakeCapture(delay=0.02))
    camera.start()
    time.sleep(0.6)
    assert 20 < camera.fps() < 60


def test_next_frame_times_out_without_a_new_frame(make_camera):
    camera = make_camera(FakeCapture(good=1))
    camera.start()
    frame = camera.next_frame(after=0, timeout=1)
    started = time.monotonic()
    assert camera.next_frame(after=frame.number, timeout=0.05) is None
    assert time.monotonic() - started < 0.5


def test_lost_camera_is_released_and_reopened(make_camera):
    broken, working = FakeCapture(good=3), FakeCapture()
    camera = make_camera(broken, None, None, working)
    camera.start()
    assert wait_for(lambda: working.reads > 3)
    assert broken.released == 1
    assert camera.status == "running"


def test_status_is_lost_while_the_camera_is_gone(make_camera):
    camera = make_camera(FakeCapture(good=2))
    camera.start()
    assert wait_for(lambda: camera.status == "lost")


def test_a_short_glitch_does_not_reopen_the_camera(make_camera):
    capture = FakeCapture()
    real_read, calls = capture.read, iter(range(10**9))
    capture.read = lambda: (False, None) if next(calls) % 4 == 3 else real_read()
    camera = make_camera(capture)
    camera.start()
    assert wait_for(lambda: capture.reads > 30)
    assert capture.released == 0


def test_an_opencv_error_while_reading_counts_as_a_failed_read(make_camera):
    broken, working = FakeCapture(), FakeCapture()

    def explode():
        raise cv2.error("device removed")

    broken.read = explode
    camera = make_camera(broken, working)
    camera.start()
    assert wait_for(lambda: working.reads > 3)


def test_start_fails_clearly_when_the_camera_is_in_use(make_camera):
    with pytest.raises(CameraError, match="other app"):
        make_camera().start()


def test_stop_releases_the_camera_and_can_be_repeated(make_camera):
    capture = FakeCapture()
    camera = make_camera(capture)
    camera.start()
    camera.stop()
    camera.stop()
    assert capture.released == 1
    assert not any(t.name == "wisp-camera" for t in threading.enumerate())


def test_stop_works_before_start(make_camera):
    make_camera(FakeCapture()).stop()


def test_a_read_that_hangs_reopens_the_camera_at_once(make_camera, monkeypatch):
    """OpenCV can wait 10 seconds for a picture, and Wisp used to allow ten of those."""
    monkeypatch.setattr("wisp.camera.HANGING_S", 0.05)
    hanging, working = FakeCapture(good=2, delay=0.002), FakeCapture()
    real_read = hanging.read

    def read():
        if hanging.reads >= 2:
            time.sleep(0.06)
        return real_read()

    hanging.read = read
    camera = make_camera(hanging, working)
    camera.start()
    started = time.monotonic()
    assert wait_for(lambda: working.reads > 3)
    assert time.monotonic() - started < 1


def test_a_camera_that_comes_back_with_another_number_is_found_by_name():
    opened, captures = [], [FakeCapture(good=2), FakeCapture()]

    def opener(info, *_):
        opened.append(info.index)
        return captures.pop(0)

    now = [CameraInfo(0, "Laptop camera", False), CameraInfo(5, REAL.name, False)]
    camera = Camera(REAL, opener=opener, retry_s=0.01, find=lambda: now)
    camera.start()
    try:
        assert wait_for(lambda: len(opened) == 2)
        assert opened == [REAL.index, 5]
    finally:
        camera.stop()


def test_another_camera_is_never_opened_in_its_place():
    opened = []

    def opener(info, *_):
        opened.append(info.name)
        return FakeCapture(good=2)

    camera = Camera(REAL, opener=opener, retry_s=0.005, find=lambda: [CameraInfo(1, "Laptop camera", False)])
    camera.start()
    try:
        assert wait_for(lambda: camera.status == "lost")
        time.sleep(0.1)
        assert opened == [REAL.name]
    finally:
        camera.stop()
