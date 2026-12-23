"""Every setting in the window, changed while a hand is working, must change what happens."""

import re
from dataclasses import replace
from pathlib import Path

import pytest

import wisp.settings_window
from tests.hands import ASPECT, fist, hand, open_hand, pointing_hand
from tests.test_scroll import Play
from wisp.gestures import State

TESTED_HERE = {
    "hand", "speed", "min_cutoff", "scroll_speed", "scroll_natural", "waves", "wave_left", "pause", "drag_hold_ms",
    "pointer", "finger_speed", "tap_max_ms",
}  # fmt: skip
TESTED_IN_TEST_APP_AND_ENGINE = {"camera", "start_on", "show_dot", "hotkey", "updates"}


def change(play, **settings):
    """What the window does when a switch or slider moves."""
    play.controller.apply(replace(play.controller.settings, **settings))


def test_no_setting_in_the_window_is_forgotten_here():
    source = Path(wisp.settings_window.__file__).read_text("utf-8")
    shown = set(re.findall(r'self\._(?:slider|toggle|choice)\(\s*card,\s*"[^"]*",\s*"(\w+)"', source))
    shown |= set(re.findall(r'_change\("(\w+)"', source))
    shown |= set(re.findall(r'"(\w+)" if self\._by_finger else', source))
    assert len(shown) >= 11
    assert shown <= TESTED_HERE | TESTED_IN_TEST_APP_AND_ENGINE


# Which hand


def moving(play, side, seconds=0.8):
    """Pinch with this hand and move. True if the pointer followed."""
    before = play.mouse.position()
    for i in range(round(seconds * 30)):
        play.send(hand(0.1 if i > 8 else 1.0, (0.4 + i * 0.006, 0.5), size=play.SIZE, side=side))
    for _ in range(6):
        play.send(hand(1.0, (0.55, 0.5), size=play.SIZE, side=side))
    return play.mouse.position() != before


@pytest.mark.parametrize(("chosen", "other"), [("right", "Left"), ("left", "Right")])
def test_a_hand_already_in_view_is_dropped_when_the_other_one_is_chosen(chosen, other):
    play = Play()
    assert moving(play, other)
    change(play, hand=chosen)
    moving(play, other, 0.5)
    assert not moving(play, other)
    assert play.controller.state is State.NO_HAND
    for _ in range(30):
        play.send(None)
    assert moving(play, chosen.title())


def test_a_hand_that_takes_the_place_of_the_chosen_one_is_not_let_in():
    play = Play(hand="right")
    assert moving(play, "Right")
    play.send(None)
    moving(play, "Left", 0.5)
    assert not moving(play, "Left")


def test_choosing_the_other_hand_in_the_middle_of_a_drag_releases_the_button():
    play = Play()
    play.hold(0.5).grab(0.7).grab(0.3, right=0.5)  # these hands are right hands
    assert play.mouse.left_is_down
    change(play, hand="left")
    play.grab(0.5, right=0.3)
    assert not play.mouse.left_is_down


def test_a_wrong_label_for_a_moment_changes_nothing():
    """In the recordings, labels were wrong for one frame in a thousand, and for longer in quick waves."""
    play = Play(hand="right").hold(0.5)
    play.hold(0.4, pinch=0.1, right=0.5)
    for _ in range(5):
        play.send(hand(0.1, (0.5 + play.at[0] * play.SIZE / ASPECT, 0.5), size=play.SIZE, side="Left"))
    assert play.controller.state is State.MOVE


def test_both_hands_work_again_after_choosing_either():
    play = Play(hand="right")
    assert not moving(play, "Left")
    change(play, hand="either")
    assert moving(play, "Left")


def test_an_ignored_hand_is_explained():
    play = Play(hand="right")
    moving(play, "Left")
    assert play.controller.ignored_side == "left"
    for _ in range(30):
        play.send(None)
    assert play.controller.ignored_side is None


# Pointer and scrolling


def distance(play):
    start = play.mouse.position()[0]
    play.hold(0.2, pinch=0.1).hold(0.5, pinch=0.1, right=0.3).hold(0.3, pinch=0.1).hold(0.4, right=-0.3)
    return play.mouse.position()[0] - start


def test_pointer_speed():
    play = Play().hold(0.5)
    normal = distance(play)
    change(play, speed=2.0)
    assert distance(play) == pytest.approx(2 * normal, rel=0.1)


def point(play):
    """Point with the index finger and move it to the right. Returns how far the pointer went."""
    start = play.mouse.position()[0]
    for _ in range(10):  # an open hand does not point, so it can come back
        play.send(hand(1.0, (0.4, 0.5), size=play.SIZE))
    for x in [0.4] * 12 + [0.4 + i * 0.004 for i in range(12)] + [0.444] * 6:
        play.send(pointing_hand(at=(x, 0.5), size=play.SIZE))
    return play.mouse.position()[0] - start


def test_pointing_with_the_finger_and_its_speed():
    play = Play()
    assert point(play) == 0
    change(play, pointer="finger")
    normal = point(play)
    change(play, finger_speed=2.0)
    assert normal > 50 and point(play) == pytest.approx(2 * normal, rel=0.1)
    change(play, pointer="pinch")
    assert point(play) == 0


def test_steadiness():
    def wobble(min_cutoff):
        play = Play().hold(0.5)
        change(play, min_cutoff=min_cutoff, still_radius=0.0001)
        play.hold(0.3, pinch=0.1, right=0.3)
        seen = []
        for i in range(60):
            play.hold(1 / 30, pinch=0.1, right=0.012 if i % 2 else -0.012)
            seen.append(play.mouse.position()[0])
        return max(seen[20:]) - min(seen[20:])

    assert wobble(1 / 3) < wobble(3)


def scrolled(play):
    before = play.scrolled[1]
    play.grab(0.5, up=1).grab(0.3).hold(0.5, up=-1)
    return play.scrolled[1] - before


def test_scrolling_speed_and_direction():
    play = Play().hold(0.5)
    normal = scrolled(play)
    change(play, scroll_speed=2.0)
    assert scrolled(play) == pytest.approx(2 * normal, rel=0.1)
    change(play, scroll_speed=1.0, scroll_natural=False)
    assert scrolled(play) == pytest.approx(-normal, rel=0.1)


# Gestures


def wave(play):
    """Flick the wrist to the left. Returns the desktops this switched to."""
    before = len(play.mouse.events)
    leans = [0] * 20 + [0, -7, -14, -21, -28, -35] + [-35] * 6 + [-28, -20, -12, -5] + [0] * 55
    for lean in leans:
        play.send(open_hand((0.5, 0.6), lean=lean))
    return [e for e in play.mouse.events[before:] if isinstance(e, str) and "desktop" in e]


def test_waving_and_its_direction():
    play = Play()
    assert wave(play) == ["next desktop"]
    change(play, wave_left="previous")
    assert wave(play) == ["previous desktop"]
    change(play, waves=False)
    assert wave(play) == []


def hold_a_fist(play):
    for pose, seconds in ((open_hand, 0.5), (fist, 1.2), (open_hand, 0.5)):
        for _ in range(round(seconds * 30)):
            play.send(pose())
    return play.controller.paused


def test_pausing_with_a_fist():
    play = Play()
    change(play, pause=False)
    assert not hold_a_fist(play)
    change(play, pause=True)
    assert hold_a_fist(play)


def test_turning_the_fist_off_while_paused_does_not_trap_anyone():
    play = Play()
    assert hold_a_fist(play)
    change(play, pause=False)
    assert not play.controller.paused


def test_time_for_a_click():
    play = Play().hold(0.5)
    play.hold(1.0, pinch=0.1).hold(0.4)
    assert "click" not in play.mouse.events
    change(play, tap_max_ms=1300)
    play.hold(1.0, pinch=0.1).hold(0.4)
    assert "click" in play.mouse.events


def test_holding_before_dragging():
    play = Play().hold(0.5)
    change(play, drag_hold_ms=200)
    play.grab(0.3).grab(0.3, right=0.5)
    assert play.controller.state is State.DRAG
    play.hold(0.5)
    change(play, drag_hold_ms=700)
    play.grab(0.3).grab(0.3, right=0.5)
    assert play.controller.state is State.SCROLL
