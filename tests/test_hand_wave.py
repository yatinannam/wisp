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
    assert sweep(detector, 1.04, 0.3, start)[0] == []  # the most seen in 950 s of normal use


def test_moving_up_or_diagonally_is_not_a_wave(detector):
    start = rest(detector, 0)
    assert sweep(detector, 2.0, 0.35, start, down=1.8)[0] == []


def test_a_loose_or_pinched_hand_does_not_wave(detector):
    start = rest(detector, 0)
    assert sweep(detector, 2.2, 0.35, start, straight=2)[0] == []


def blurred(detector, start, xs, side_step=1 / 30):
    """One entry per frame: a position in hand sizes, or None when the camera lost the hand."""
    found = []
    for i, x in enumerate(xs, 1):
        f = None if x is None else features(1.0, (0.2 + x * SCALE, 0.5), SCALE, straight=4)
        found.append(detector.update(start + i * side_step, f))
    return [f for f in found if f], start + len(xs) * side_step


LOST = None
# Recorded waves. The hand blurs and disappears in the middle of each one.
REAL_LEFT = (3.4, 3.4, 3.4, 3.3, 3.2, 2.9, 2.7, LOST, LOST, LOST, LOST, 1.6, 1.5, 1.4, 1.3, 1.2, 1.2, 1.2)
REAL_LEFT_2 = (4.4, 4.4, 4.4, 4.3, 4.2, 4.0, LOST, LOST, LOST, LOST, 2.7, 2.6, 2.5, 2.5, 2.5, 2.5)


@pytest.mark.parametrize("path", [REAL_LEFT, REAL_LEFT_2])
@pytest.mark.parametrize("mirrored", [False, True])
def test_real_waves_that_blur_out_of_sight_are_noticed(detector, path, mirrored):
    if mirrored:
        path = [None if x is None else 5 - x for x in path]
    assert blurred(detector, 0, path)[0] == ["right" if mirrored else "left"]


def test_a_real_wave_that_disappears_for_a_third_of_a_second(detector):
    path = [5.7] * 6 + [5.6, 5.5, 5.4, 5.0, 4.8] + [LOST] * 9 + [2.8, 2.9, 2.9, 2.9]
    assert blurred(detector, 0, path)[0] == ["left"]


def test_bringing_the_hand_back_does_not_undo_the_wave(detector):
    """Recorded: after a short rest, the hand came back faster than it left."""
    found, now = blurred(detector, 0, REAL_LEFT_2)
    back = [2.5] * 8 + [2.6, 2.8, 3.0, 3.3, 3.6, 4.0, 4.5, 5.0, 5.5, 5.6, 5.6]
    assert found + blurred(detector, now, back)[0] == ["left"]


def test_several_waves_the_same_way_all_count(detector):
    """Going left, back, left, back, left moves on three desktops."""
    now, seen = rest(detector, 0, x=0.8), []
    for _ in range(3):
        found, now = sweep(detector, -2.2, 0.3, now, x=0.8)
        _, now = sweep(detector, 2.2, 0.4, now, x=0.8 - 2.2 * SCALE)
        seen += found + _
    assert seen == ["left"] * 3


def test_waving_the_other_way_works_after_a_moment(detector):
    start = rest(detector, 0)
    found, now = sweep(detector, 2.2, 0.35, start)
    now = rest(detector, now, x=0.5 + 2.2 * SCALE, seconds=1.4)
    assert found + sweep(detector, -2.2, 0.35, now, x=0.5 + 2.2 * SCALE)[0] == ["right", "left"]


def test_a_hand_that_vanishes_for_long_and_returns_elsewhere_is_not_a_wave(detector):
    found, _ = blurred(detector, 0, [1.0] * 15 + [LOST] * 12 + [4.0] * 10)
    assert found == []


def test_a_resting_hand_that_reappears_elsewhere_is_not_a_wave(detector):
    """Without any movement before the gap, it is probably another hand."""
    assert blurred(detector, 0, [1.0] * 15 + [LOST] * 3 + [4.0] * 10)[0] == []


def test_quickly_moving_a_resting_hand_is_not_a_wave(detector):
    """Recorded in normal use: nearly still, then out of sight, then at rest further along."""
    path = [2.5] * 8 + [2.55, 2.6, 2.6, 2.65, 2.7] + [LOST] * 5 + [4.3, 4.2, 4.1, 4.1, 4.1]
    assert blurred(detector, 0, path)[0] == []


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


@pytest.mark.parametrize("side", ["Left", "Right"])
@pytest.mark.parametrize("direction", ["left", "right"])
def test_both_hands_can_wave_both_ways(side, direction):
    """The label even changes to the other hand halfway, as it did in recordings."""
    play, other = Play(), {"Left": "Right", "Right": "Left"}[side]
    start, step = (0.8, -1) if direction == "left" else (0.2, 1)
    for _ in range(15):
        play.send(open_hand((start, 0.5), side=side))
    for i in range(1, 4):
        play.send(open_hand((start + step * 0.04 * i, 0.5), side=side))
    for _ in range(4):
        play.send(None)
    for i in range(12):
        play.send(open_hand((start + step * min(0.38 + 0.02 * i, 0.45), 0.5), side=other))
    assert play.mouse.events == ["next desktop" if direction == "left" else "previous desktop"]


def test_the_other_hand_resting_in_view_does_not_matter():
    play = Play()
    for x in [0.75] * 15 + [0.75 - 0.045 * i for i in range(1, 11)] + [0.3] * 5:
        play.send((open_hand((x, 0.3)), hand(1.0, (0.1, 0.8), size=0.2, side="Left")))
    assert play.mouse.events == ["next desktop"]


def test_a_wave_that_looks_pinched_for_a_moment_still_counts_and_never_clicks():
    """Blur can make the fingers look closed."""
    play = Play()
    for _ in range(20):
        play.send(open_hand((0.75, 0.5)))
    for i in range(1, 11):
        found = open_hand((0.75 - 0.045 * i, 0.5))
        if i in (5, 6):
            found.points[4] = found.points[8]
        play.send(found)
    for _ in range(20):
        play.send(open_hand((0.3, 0.5)))
    assert [e for e in play.mouse.events if e != "move"] == ["next desktop"]


def test_a_wave_works_straight_after_the_hand_appears():
    play = Play()
    for i in range(12):
        play.send(open_hand((0.85 - 0.05 * i, 0.5)))
    assert play.mouse.events == ["next desktop"]
    assert np.isfinite(ASPECT)
