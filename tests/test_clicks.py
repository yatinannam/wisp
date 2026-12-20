"""From a scripted hand all the way to mouse calls."""

import time

import numpy as np
import pytest

from tests.hands import ASPECT, hand
from tests.test_control import Play, two
from wisp.gestures import Action, State

TAP, GAP = 0.3, 0.14


def buttons(play):
    return [e for e in play.mouse.events if e != "move"]


def ready(**settings):
    play = Play(**{"drag_hold_ms": 1, **settings})
    play.hold(0.6)
    return play


def test_a_tap_clicks_without_moving_the_pointer():
    play = ready()
    play.hold(TAP, pinch=0.1)
    play.hold(0.6)
    assert play.mouse.events == ["click"]
    assert play.mouse.position() == (960, 540)
    assert play.controller.last_action == "click"


def test_every_tap_clicks_at_once_so_windows_sees_double_clicks():
    play = ready()
    for _ in range(3):
        play.hold(TAP, pinch=0.1)
        play.hold(GAP)
        assert play.mouse.events.count("click") == len(play.mouse.events)
    assert play.mouse.events == ["click"] * 3
    assert play.mouse.position() == (960, 540)
    assert play.controller.last_action == "double-click"
    play.hold(1)
    play.hold(TAP, pinch=0.1)
    play.hold(GAP)
    assert play.controller.last_action == "click"


def test_a_middle_finger_pinch_drags():
    play = ready()
    play.hold(0.8, middle=0.1, x=0.5, to=0.6)
    assert play.controller.state is State.DRAG
    assert play.controller.last_action == "drag"
    play.hold(0.5, x=0.6)
    assert buttons(play) == ["left down", "left up"]
    assert play.mouse.events[0] == "left down"
    assert play.mouse.events[-1] == "left up"
    assert play.mouse.position()[0] > 1000


def bending(degrees, pinch=0.1, middle=None):
    """A hand resting on its wrist, bent by so many degrees in the picture."""
    found = hand(pinch, middle=middle)
    points = found.points[:, :2] * (ASPECT, 1)
    angle = np.radians(degrees)
    turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    found.points[:, :2] = ((points - points[0]) @ turn.T + points[0]) / (ASPECT, 1)
    return found


def test_bending_a_resting_wrist_moves_the_pointer():
    play = ready()
    for i in range(20):
        play.send(bending(i))
    assert play.controller.state is State.MOVE
    assert np.hypot(*np.subtract(play.mouse.position(), (960, 540))) > 120


def test_bending_a_resting_wrist_can_also_drag():
    play = ready()
    for i in range(20):
        play.send(bending(i, pinch=1.0, middle=0.1))
    assert play.controller.state is State.DRAG


def test_opening_the_fingers_at_the_end_of_a_quick_move_does_not_drag_the_pointer():
    play = ready()
    play.hold(0.5, pinch=0.1, x=0.4, to=0.5)
    before = play.mouse.position()
    for pinch in (0.3, 0.6, 0.9, 1.0):
        play.send(hand(pinch, (0.5, 0.5)))
    play.hold(0.3)
    assert play.mouse.position() == pytest.approx(before, abs=25)


def test_a_wobble_does_not_stall_a_moving_pointer():
    play = ready()
    play.hold(0.5, pinch=0.1, x=0.4, to=0.5)
    seen = []
    for i, pinch in enumerate((0.1, 0.1, 0.4, 0.4, 0.1, 0.1), 1):
        play.send(hand(pinch, (0.5 + 0.007 * i, 0.5)))
        seen.append(play.mouse.position()[0])
    assert play.controller.state is State.MOVE
    assert all(b > a for a, b in zip(seen, seen[1:]))


def test_a_resting_pointer_waits_while_the_fingers_open():
    play = ready()
    play.hold(0.5, pinch=0.1, x=0.4, to=0.5)
    rest = play.hold(0.5, pinch=0.1)
    for i in range(1, 3):
        play.send(hand(0.4, (0.5 + 0.01 * i, 0.5)))
        assert play.mouse.position() == rest


def test_a_middle_finger_tap_right_clicks():
    play = ready()
    play.hold(TAP, middle=0.1)
    play.hold(0.5)
    assert play.mouse.events == ["right-click"]
    assert play.controller.last_action == "right-click"


def test_a_click_waits_for_the_pointer_to_arrive():
    """With gliding on, the pointer can still be on its way when the tap ends."""
    play = ready()
    play.hold(0.5, pinch=0.1, x=0.5, to=0.55)
    play.controller._glider.go((700, 700))
    play.controller._run_actions([Action.CLICK])
    assert play.mouse.position() == (700, 700)
    assert play.mouse.events[-1] == "click"
    play.controller.stop()


def test_the_other_hand_can_take_over_right_after_a_tap():
    play = Play()
    for _ in range(18):
        play.send(two())
    for _ in range(9):
        play.send(two(right=0.1))
    for _ in range(2):
        play.send(two())
    for i in range(20):
        play.send(two(left=0.1, left_x=0.25 + 0.005 * i))
    assert buttons(play) == ["click"]
    assert play.mouse.events[0] == "click"
    assert play.mouse.position()[0] > 1000


def in_a_drag():
    play = ready()
    play.hold(0.5, middle=0.1, x=0.5, to=0.55)
    assert play.mouse.left_is_down
    return play


def test_stopping_in_a_drag_releases_the_button():
    play = in_a_drag()
    play.controller.stop()
    assert not play.mouse.left_is_down
    play.hold(0.3, middle=0.1)
    assert not play.mouse.left_is_down


def test_an_error_in_a_drag_releases_the_button():
    play = in_a_drag()
    play.mouse.move_to = lambda *_: 1 / 0
    play.hold(0.3, middle=0.1, x=0.5, to=0.7)
    assert not play.mouse.left_is_down
    assert "Control stopped" in play.controller.notice


def test_a_frozen_camera_in_a_drag_releases_the_button():
    play = in_a_drag()
    time.sleep(0.9)
    assert not play.mouse.left_is_down
    # When pictures come back, the old pinch must not carry on by itself.
    play.hold(0.5, middle=0.1)
    assert not play.mouse.left_is_down
    play.hold(0.6)
    play.hold(TAP, pinch=0.1)
    play.hold(0.5)
    assert play.controller.last_action == "click"
    play.controller.stop()


def test_a_steady_drag_is_not_cut_off_by_the_watchdog():
    play = in_a_drag()
    for _ in range(40):
        play.send(hand(at=(0.55, 0.5), middle=0.1))
        time.sleep(0.02)
    assert play.mouse.left_is_down
    play.controller.stop()


def test_only_a_drag_ever_holds_the_button():
    play = ready()
    for gap in (GAP, 0.5):
        for _ in range(2):
            play.hold(TAP, pinch=0.1)
            assert not play.mouse.left_is_down
            play.hold(gap)
            assert not play.mouse.left_is_down
