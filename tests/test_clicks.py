"""From a scripted hand all the way to mouse calls."""

import time

import pytest

from tests.hands import hand
from tests.test_control import Play, two
from wisp.gestures import State

TAP = 0.13


def buttons(play):
    return [e for e in play.mouse.events if e != "move"]


def ready(**settings):
    play = Play(**settings)
    play.hold(0.6)
    return play


def test_a_tap_clicks_without_moving_the_pointer():
    play = ready()
    play.hold(TAP, pinch=0.1)
    play.hold(0.6)
    assert play.mouse.events == ["left down", "left up"]
    assert play.mouse.position() == (960, 540)
    assert play.controller.last_action == "click"


def test_a_double_tap_is_two_clicks_on_the_same_spot():
    play = ready()
    for _ in range(2):
        play.hold(TAP, pinch=0.1)
        play.hold(TAP)
    play.hold(0.5)
    assert play.mouse.events == ["left down", "left up"] * 2
    assert play.controller.last_action == "double-click"


def test_tap_and_hold_drags():
    play = ready()
    play.hold(TAP, pinch=0.1)
    play.hold(TAP)
    play.hold(0.8, pinch=0.1, x=0.5, to=0.6)
    assert play.controller.state is State.DRAG
    assert play.controller.last_action == "drag"
    play.hold(0.5, x=0.6)
    assert buttons(play) == ["left down", "left up"]
    assert play.mouse.events[0] == "left down"
    assert play.mouse.events[-1] == "left up"
    assert play.mouse.position()[0] > 1000


def test_a_middle_finger_tap_right_clicks():
    play = ready()
    play.hold(TAP, middle=0.1)
    play.hold(0.5)
    assert play.mouse.events == ["right click"]
    assert play.controller.last_action == "right-click"


def test_a_click_waits_for_the_pointer_to_arrive():
    """With gliding on, the pointer can still be on its way when the tap ends."""
    play = ready()
    play.hold(0.5, pinch=0.1, x=0.5, to=0.55)
    play.controller._glider.go((700, 700))
    play.controller._run_actions([__import__("wisp.gestures", fromlist=["x"]).Action.LEFT_DOWN])
    assert play.mouse.position() == (700, 700)
    assert play.mouse.events[-1] == "left down"
    play.controller.stop()


def test_the_other_hand_can_take_over_right_after_a_tap():
    play = Play()
    for _ in range(18):
        play.send(two())
    for _ in range(4):
        play.send(two(right=0.1))
    for _ in range(2):
        play.send(two())
    for i in range(20):
        play.send(two(left=0.1, left_x=0.25 + 0.005 * i))
    assert buttons(play) == ["left down", "left up"]
    assert play.mouse.events.index("left up") < play.mouse.events.index("move")
    assert play.mouse.position()[0] > 1000


def in_a_drag():
    play = ready()
    play.hold(TAP, pinch=0.1)
    play.hold(TAP)
    play.hold(0.5, pinch=0.1)
    assert play.mouse.left_is_down
    return play


def test_stopping_in_a_drag_releases_the_button():
    play = in_a_drag()
    play.controller.stop()
    assert not play.mouse.left_is_down
    play.hold(0.3, pinch=0.1)
    assert not play.mouse.left_is_down


def test_an_error_in_a_drag_releases_the_button():
    play = in_a_drag()
    play.mouse.move_to = lambda *_: 1 / 0
    play.hold(0.3, pinch=0.1, x=0.5, to=0.7)
    assert not play.mouse.left_is_down
    assert "Control stopped" in play.controller.notice


def test_a_frozen_camera_in_a_drag_releases_the_button():
    play = in_a_drag()
    time.sleep(0.9)
    assert not play.mouse.left_is_down
    # When pictures come back, the old pinch must not carry on by itself.
    play.hold(0.5, pinch=0.1)
    assert not play.mouse.left_is_down
    play.hold(0.4)
    play.hold(TAP, pinch=0.1)
    play.hold(0.5)
    assert play.controller.last_action == "click"
    play.controller.stop()


def test_a_steady_drag_is_not_cut_off_by_the_watchdog():
    play = in_a_drag()
    for _ in range(40):
        play.send(hand(0.1))
        time.sleep(0.02)
    assert play.mouse.left_is_down
    play.controller.stop()


@pytest.mark.parametrize("limit", [300, 400, 500, 900])
def test_double_taps_fit_a_shorter_windows_limit(limit):
    play = Play(double_click_ms=limit)
    s = play.controller.settings
    used = play.controller.second_pinch_ms
    assert used <= s.second_pinch_ms
    assert limit < 350 or used + s.tap_max_ms < limit
    assert used > 0
