"""What the dot by the pointer shows while a pinch is not decided yet, and just after a click or a wave."""

import pytest

from tests.hands import hand, open_hand
from tests.test_scroll import Play
from wisp import control
from wisp.gestures import Look, State


@pytest.fixture
def play(monkeypatch):
    made = Play()
    monkeypatch.setattr(control.time, "monotonic", lambda: made.now)
    return made.hold(0.5)


def look(play):
    return play.controller.look


def test_an_index_pinch_shows_when_a_click_is_possible_and_when_it_is_too_late(play):
    assert look(play) is State.HOVER
    assert look(play.hold(0.3, pinch=0.1)) is State.PRESSED
    assert look(play.hold(0.8, pinch=0.1)) is State.MOVE  # letting go now does nothing
    before = list(play.mouse.events)
    play.hold(0.3)
    assert "click" not in play.mouse.events[len(before):]


def test_a_click_is_confirmed_for_a_moment(play):
    play.hold(0.2, pinch=0.1)
    while "click" not in play.mouse.events:
        play.hold(1 / 30)
    assert look(play) is Look.CLICKED
    assert look(play.hold(0.3)) is State.HOVER


def test_a_pinch_right_after_a_click_warns_that_it_selects(play):
    play.hold(0.2, pinch=0.1)
    while "click" not in play.mouse.events:
        play.hold(1 / 30)
    assert look(play.hold(0.1).hold(0.15, pinch=0.1)) is Look.WILL_DRAG


def test_the_middle_finger_looks_different_and_warns_before_a_drag(play):
    assert look(play.grab(0.3)) is Look.MIDDLE
    assert look(play.grab(0.4)) is Look.WILL_DRAG


def test_a_right_click_is_confirmed(play):
    play.grab(0.2)
    while "right-click" not in play.mouse.events:
        play.hold(1 / 30)
    assert look(play) is Look.RIGHT_CLICKED


def test_pointing_warns_only_when_it_is_too_late_for_a_click(monkeypatch):
    from tests.test_pointing import Finger

    finger = Finger()
    monkeypatch.setattr(control.time, "monotonic", lambda: finger.now)
    finger.go(0.6)
    finger.go(0.3, pinch=0.1)
    assert finger.controller.look is State.PRESSED
    finger.go(0.8, pinch=0.1)
    assert finger.controller.look is Look.WILL_DRAG


def test_a_wave_is_named_for_as_long_as_the_way_back_does_not_count(play):
    leans = [0] * 20 + [0, -7, -14, -21, -28, -35] + [-35] * 6
    for lean in leans:
        play.send(open_hand((0.5, 0.6), lean=lean))
    assert play.mouse.events[-1] == "next desktop" and play.controller.hint == "Next desktop"
    for _ in range(50):
        play.send(hand(1.0, (0.5, 0.6)))
    assert play.controller.hint is None
