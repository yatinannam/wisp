import subprocess
import sys
import threading

import numpy as np
import pytest

from wisp.camera import Frame
from wisp.tracker import Tracker, hands_from_result


def blank(number, captured_at):
    return Frame(np.zeros((360, 640, 3), np.uint8), captured_at, number)


class Results:
    def __init__(self):
        self.items, self._new = [], threading.Condition()

    def __call__(self, result):
        with self._new:
            self.items.append(result)
            self._new.notify_all()

    def wait(self, count, timeout=10):
        with self._new:
            assert self._new.wait_for(lambda: len(self.items) >= count, timeout)
            return self.items


@pytest.fixture
def results():
    return Results()


@pytest.fixture
def tracker(results):
    tracker = Tracker(results)
    yield tracker
    tracker.close()


def test_blank_frame_has_no_hand_and_keeps_its_frame_details(tracker, results):
    tracker.submit(blank(number=7, captured_at=1.5))
    result = results.wait(1)[0]
    assert result.hands == ()
    assert result.frame_number == 7
    assert result.captured_at == 1.5
    assert result.finished_at > 0
    assert result.aspect == pytest.approx(16 / 9)


def test_frames_in_the_same_millisecond_are_accepted(tracker, results):
    tracker.submit(blank(1, captured_at=2.0))
    results.wait(1)
    tracker.submit(blank(2, captured_at=2.0001))
    assert results.wait(2)[1].frame_number == 2


def test_submit_after_close_is_ignored(results):
    tracker = Tracker(results)
    tracker.close()
    tracker.close()
    tracker.submit(blank(1, captured_at=1.0))
    assert results.items == []


def test_hand_is_read_from_a_mediapipe_result():
    class Point:
        x, y, z = 0.25, 0.5, -0.1

    class Side:
        category_name, score = "Right", 0.9

    class Raw:
        hand_landmarks, handedness = [[Point()] * 21] * 2, [[Side()]] * 2
        hand_world_landmarks = [[Point()] * 21] * 2

    hands = hands_from_result(Raw())
    assert len(hands) == 2
    hand = hands[0]
    assert hand.points.shape == (21, 3)
    assert hand.points.dtype == np.float32
    assert hand.points[8] == pytest.approx([0.25, 0.5, -0.1])
    assert (hand.handedness, hand.score) == ("Right", 0.9)
    assert hand.world.shape == (21, 3)


def test_unused_heavy_modules_are_not_loaded():
    code = (
        "import sys, wisp.tracker;"
        "print(any(m.startswith('matplotlib.') and hasattr(sys.modules[m], '__file__') for m in sys.modules))"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"
