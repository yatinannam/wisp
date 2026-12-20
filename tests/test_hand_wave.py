import numpy as np
import pytest

from tests.hands import ASPECT, features, hand, open_hand
from tests.test_control import Play
from wisp.config import Settings
from wisp.hand_wave import WaveDetector

SCALE = 0.2


def sweep(detector, distance, seconds, start=0.0, fps=30, straight=4, down=0.0, x=0.5):
    """Move an open hand sideways by `distance` hand sizes. Returns the waves noticed and the end time."""
    found, frames = [], max(1, round(seconds * fps))
    for i in range(1, frames + 1):
        at = (x + distance * SCALE * i / frames, 0.5 + down * SCALE * i / frames)
        found.append(detector.update(start + i / fps, features(1.0, at, SCALE, straight=straight)))
    return [f for f in found if f], start + frames / fps


@pytest.fixture
def detector():
    return WaveDetector(Settings())


def rest(detector, start, x=0.5, seconds=0.5):
    return sweep(detector, 0, seconds, start, x=x)[1]


@pytest.mark.parametrize("fps", [15, 30])
@pytest.mark.parametrize(("distance", "direction"), [(2.2, "right"), (-2.2, "left")])
def test_a_quick_wave_is_noticed_once(detector, fps, distance, direction):
    start = rest(detector, 0)
    assert sweep(detector, distance, 0.35, start, fps)[0] == [direction]


def test_slow_or_short_movement_is_not_a_wave(detector):
    start = rest(detector, 0)
    assert sweep(detector, 3.0, 2.0, start)[0] == []
    start = rest(detector, start + 3)
    assert sweep(detector, 1.0, 0.3, start)[0] == []  # the most seen in 950 s of normal use


def test_moving_up_or_diagonally_is_not_a_wave(detector):
    start = rest(detector, 0)
    assert sweep(detector, 2.0, 0.35, start, down=1.8)[0] == []


def test_a_loose_or_pinched_hand_does_not_wave(detector):
    start = rest(detector, 0)
    assert sweep(detector, 2.2, 0.35, start, straight=2)[0] == []


def test_bringing_the_hand_back_does_not_undo_the_wave(detector):
    start = rest(detector, 0)
    found, now = sweep(detector, 2.2, 0.35, start)
    back, now = sweep(detector, -2.2, 0.35, now, x=0.5 + 2.2 * SCALE)
    assert found + back == ["right"]


def test_waving_again_after_a_moment_works(detector):
    start, seen = rest(detector, 0, x=0.9), []
    for _ in range(3):
        found, now = sweep(detector, -2.2, 0.35, start, x=0.9)
        _, now = sweep(detector, 2.2, 0.6, now, x=0.9 - 2.2 * SCALE)
        start = rest(detector, now, x=0.9, seconds=0.6)
        seen += found
    assert seen == ["left"] * 3


def test_a_hand_that_vanishes_and_returns_elsewhere_is_not_a_wave(detector):
    now = rest(detector, 0, x=0.2)
    for i in range(1, 4):
        detector.update(now + i / 30, None)
    assert sweep(detector, 0.0, 0.3, now + 0.13, x=0.8)[0] == []


def test_a_jump_between_two_frames_is_a_tracking_mistake(detector):
    now = rest(detector, 0, x=0.3)
    assert sweep(detector, 0, 0.3, now, x=0.7)[0] == []


def wave(play, direction, seconds=0.35):
    frames = round(seconds * 30)
    start, end = (0.75, 0.3) if direction == "left" else (0.3, 0.75)
    for _ in range(15):
        play.send(open_hand((start, 0.5)))
    for i in range(1, frames + 1):
        play.send(open_hand((start + (end - start) * i / frames, 0.5)))
    for _ in range(20):
        play.send(open_hand((end, 0.5)))


def test_waves_switch_desktops_like_a_touchpad():
    play = Play()
    wave(play, "left")
    assert play.mouse.events == ["next desktop"]
    assert play.controller.last_action == "next desktop"
    play.hold(1.2)
    wave(play, "right")
    assert play.mouse.events == ["next desktop", "previous desktop"]


def test_the_direction_can_be_swapped():
    play = Play(wave_left="previous")
    wave(play, "left")
    assert play.mouse.events == ["previous desktop"]


def test_waves_can_be_turned_off():
    play = Play(waves=False)
    wave(play, "left")
    assert play.mouse.events == []


def test_a_fast_move_while_pinched_is_not_a_wave():
    play = Play()
    play.hold(0.6, x=0.2)
    for i in range(12):
        play.send(hand(0.1, (0.2 + 0.05 * i, 0.5), size=0.2))
    play.hold(0.4, x=0.8)
    assert not any("desktop" in e for e in play.mouse.events)


def test_a_wave_works_straight_after_the_hand_appears():
    play = Play()
    for i in range(12):
        play.send(open_hand((0.85 - 0.05 * i, 0.5)))
    assert play.mouse.events == ["next desktop"]
    assert np.isfinite(ASPECT)
