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
        camera = Camera(REAL, opener=lambda *_: queue.pop(0) if queue else None, retry_s=0.01, **options)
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
