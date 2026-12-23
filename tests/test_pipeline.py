import threading
import time

import numpy as np
import pytest

from wisp import power
from wisp.camera import Frame
from wisp.pipeline import Pipeline
from wisp.tracker import TrackResult


class FakeCamera:
    """Gives out a new frame every 5 ms, newest only, like the real one."""

    def __init__(self):
        self.status, self.stopped, self._zero = "running", False, time.perf_counter()

    def start(self):
        pass

    def stop(self):
        self.stopped = True

    def fps(self):
        return 200.0

    def latest(self):
        now = time.perf_counter()
        return Frame(np.zeros((4, 4, 3), np.uint8), now, int((now - self._zero) / 0.005) + 1)

    def next_frame(self, after, timeout):
        end = time.perf_counter() + timeout
        while time.perf_counter() < end:
            frame = self.latest()
            if frame.number > after:
                return frame
            time.sleep(0.001)
        return None


class SlowTracker:
    """Takes 40 ms a frame and, like MediaPipe, must not be handed frames while busy."""

    def __init__(self, on_result):
        self.on_result, self.numbers, self.busy, self.overlaps, self.closed = on_result, [], False, 0, False

    def submit(self, frame):
        self.overlaps += self.busy
        self.busy = True
        self.numbers.append(frame.number)
        threading.Timer(0.04, self._finish, [frame]).start()

    def _finish(self, frame):
        self.busy = False
        self.on_result(TrackResult(frame.number, frame.captured_at, time.perf_counter(), (), 1.0))

    def close(self):
        self.closed = True


@pytest.fixture
def running():
    made = {}

    def factory(on_result):
        made["tracker"] = SlowTracker(on_result)
        return made["tracker"]

    camera = FakeCamera()
    pipeline = Pipeline(camera, tracker_factory=factory)
    pipeline.start()
    yield pipeline, camera, made
    pipeline.stop()


def test_a_slow_tracker_skips_to_the_newest_frame(running):
    pipeline, _, made = running
    time.sleep(0.6)
    tracker = made["tracker"]
    steps = np.diff(tracker.numbers)
    assert len(steps) > 5
    assert np.median(steps) >= 6
    assert tracker.overlaps == 0


def test_delay_does_not_build_up(running):
    pipeline, _, _ = running
    time.sleep(0.8)
    assert pipeline.snapshot().delay_p95_ms < 90


def test_snapshot_reports_rates_and_the_latest_result(running):
    pipeline, _, _ = running
    time.sleep(0.6)
    snap = pipeline.snapshot()
    assert snap.frame is not None
    assert snap.result is not None
    assert 10 < snap.tracking_fps < 30
    assert snap.camera_fps > 0
    assert snap.cpu_percent >= 0
    assert snap.camera_status == "running"


def test_results_are_passed_on():
    seen = []
    pipeline = Pipeline(FakeCamera(), tracker_factory=SlowTracker, on_result=seen.append)
    pipeline.start()
    time.sleep(0.3)
    pipeline.stop()
    assert len(seen) > 2


def test_full_speed_is_kept_only_while_running(running):
    pipeline, _, _ = running
    assert power.slowdown_is_blocked()
    pipeline.stop()
    assert not power.slowdown_is_blocked()


def test_stop_closes_everything_and_can_be_repeated(running):
    pipeline, camera, made = running
    time.sleep(0.1)
    pipeline.stop()
    pipeline.stop()
    assert camera.stopped
    assert made["tracker"].closed
    assert not any(t.name == "wisp-tracking" for t in threading.enumerate())


def test_a_lost_result_does_not_stop_tracking_for_good():
    class ForgetfulTracker(SlowTracker):
        def _finish(self, frame):
            self.busy = False
            if len(self.numbers) != 1:
                super()._finish(frame)

    pipeline = Pipeline(FakeCamera(), tracker_factory=ForgetfulTracker, result_timeout_s=0.1)
    pipeline.start()
    time.sleep(0.5)
    result = pipeline.snapshot().result
    pipeline.stop()
    assert result is not None


class FastTracker(SlowTracker):
    """Finds a hand only when told to."""

    hands = ()

    def _finish(self, frame):
        self.busy = False
        self.on_result(TrackResult(frame.number, frame.captured_at, time.perf_counter(), type(self).hands, 1.0))


def test_without_a_hand_it_looks_less_often_until_one_appears():
    class Tracker(FastTracker):
        pass

    pipeline = Pipeline(FakeCamera(), tracker_factory=Tracker, idle_after_s=0.3)
    pipeline.start()
    try:
        time.sleep(0.2)
        assert not pipeline.snapshot().idle
        time.sleep(0.4)
        assert pipeline.snapshot().idle
        assert not power.slowdown_is_blocked()
        before = pipeline.snapshot().result.frame_number
        numbers = pipeline._tracker.numbers
        looks = len(numbers)
        time.sleep(0.8)
        assert 2 <= len(numbers) - looks <= 5
        assert pipeline.snapshot().result.frame_number > before

        Tracker.hands = ("a hand",)
        time.sleep(0.4)
        assert not pipeline.snapshot().idle
        assert power.slowdown_is_blocked()
        looks = len(numbers)
        time.sleep(0.5)
        assert len(numbers) - looks >= 7
    finally:
        pipeline.stop()


def test_an_error_in_the_tracker_does_not_end_tracking():
    made = []

    class Fragile(FastTracker):
        def __init__(self, on_result):
            super().__init__(on_result)
            made.append(self)

        def submit(self, frame):
            if len(made) == 1:
                raise RuntimeError("graph has errors")
            super().submit(frame)

    pipeline = Pipeline(FakeCamera(), Fragile)
    pipeline.start()
    try:
        end = time.monotonic() + 3
        while pipeline.snapshot().result is None and time.monotonic() < end:
            time.sleep(0.01)
        assert pipeline.snapshot().result is not None
        assert len(made) == 2 and made[0].closed and pipeline.snapshot().warning is None
    finally:
        pipeline.stop()


def test_a_tracker_that_keeps_failing_is_reported(monkeypatch):
    monkeypatch.setattr("wisp.pipeline.AFTER_ERROR_S", 0.001)

    class Broken(SlowTracker):
        def submit(self, frame):
            raise RuntimeError("graph has errors")

    pipeline = Pipeline(FakeCamera(), Broken)
    pipeline.start()
    try:
        end = time.monotonic() + 3
        while not pipeline.snapshot().warning and time.monotonic() < end:
            time.sleep(0.01)
        assert "tracking" in pipeline.snapshot().warning
    finally:
        pipeline.stop()
