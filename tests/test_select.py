"""Selecting: a tap, then a pinch that moves, as on a touchpad. Timings are from a recording."""

import pytest

from tests.test_scroll import Play as BasePlay
from wisp.gestures import State
from wisp.input_win import Mouse


class Play(BasePlay):
    def pinch(self, seconds, **movement):
        return self.hold(seconds, pinch=0.1, **movement)


def tapped(gap, **settings):
    """Just after a tap, with the fingers open for `gap` seconds."""
    return Play(**settings).hold(0.6).pinch(0.13).hold(gap)


@pytest.mark.parametrize("gap", [0.07, 0.14, 0.24, 0.34])
def test_a_tap_and_then_a_pinch_that_moves_selects(gap):
    play = tapped(gap).pinch(0.2).pinch(0.5, right=0.5)
    assert play.controller.state is State.DRAG
    assert play.buttons == ["click", "left down"]
    assert play.mouse.events.index("left down") < play.mouse.events.index("move")
    assert play.mouse.position()[0] > 960
    play.hold(0.4)
    assert play.buttons == ["click", "left down", "left up"]


def test_moving_at_once_selects_too():
    assert tapped(0.1).pinch(0.4, right=0.6).buttons == ["click", "left down"]


@pytest.mark.parametrize("gap", [0.5, 0.8, 2])
def test_waiting_after_a_tap_moves_the_pointer_as_usual(gap):
    play = tapped(gap).pinch(0.5, right=0.5)
    assert play.controller.state is State.MOVE
    assert play.buttons == ["click"]


def test_two_taps_are_still_a_double_click():
    play = tapped(0.14).pinch(0.13).hold(1)
    assert play.buttons == ["click", "click"]
    assert play.controller.last_action == "double-click"


def test_selecting_after_a_double_click():
    play = tapped(0.14).pinch(0.13).hold(0.14).pinch(0.5, right=0.5).hold(0.5)
    assert play.buttons == ["click", "click", "left down", "left up"]


def test_a_second_pinch_that_stays_still_does_nothing():
    play = tapped(0.14).pinch(1.5).hold(0.5)
    assert play.buttons == ["click"]


def test_the_next_pinch_after_selecting_only_moves():
    play = tapped(0.14).pinch(0.5, right=0.5).hold(0.15).pinch(0.5, right=-0.5).hold(0.5)
    assert play.buttons == ["click", "left down", "left up"]


def test_a_right_click_does_not_start_it():
    play = Play().hold(0.6).grab(0.13).hold(0.14).pinch(0.5, right=0.5)
    assert play.controller.state is State.MOVE


def test_a_tap_and_then_the_middle_finger_scrolls():
    play = tapped(0.14).grab(0.5, up=1)
    assert play.controller.state is State.SCROLL
    assert play.buttons == ["click"]


def test_the_pointer_follows_the_index_finger_and_a_loose_middle_finger_changes_nothing():
    play = tapped(0.14).pinch(0.5, right=0.5)
    for _ in range(15):
        play.send(BasePlay_hand(play))
    assert play.controller.state is State.DRAG


def BasePlay_hand(play):
    """Still pinched, with the middle finger far away."""
    from tests.hands import ASPECT, hand

    return hand(0.12, (0.5 + play.at[0] * play.SIZE / ASPECT, 0.5), size=play.SIZE)


def test_losing_the_hand_while_selecting_lets_go():
    play = tapped(0.14).pinch(0.5, right=0.5)
    for _ in range(30):
        play.send(None)
    assert play.buttons == ["click", "left down", "left up"]


def test_it_can_be_turned_off():
    assert tapped(0.14, select_ms=1).pinch(0.5, right=0.5).controller.state is State.MOVE


# Windows must not take the press for the second half of a double-click


@pytest.fixture
def mouse(monkeypatch):
    class Fake(Mouse):
        def __init__(self):
            super().__init__()
            self.at, self.top, self.pressed_at, self.now = (500, 300), 0, [], 10.0

        def position(self):
            return self.at

        def move_to(self, x, y):
            self.at = (x, max(y, self.top))

        def _send(self, flags, dx=0, dy=0, data=0):
            if flags == 0x02:
                self.pressed_at.append(self.at)

    fake = Fake()
    monkeypatch.setattr("wisp.input_win.buttons_are_swapped", lambda: False)
    monkeypatch.setattr("wisp.input_win.time.monotonic", lambda: fake.now)
    return fake


def test_a_drag_right_after_a_click_is_pressed_a_little_higher(mouse):
    mouse.click()
    mouse.now += 0.3
    mouse.start_drag()
    (_, first), (x, second) = mouse.pressed_at
    assert x == 500
    assert 3 <= first - second <= 6


def test_at_the_top_of_the_screen_it_is_pressed_lower(mouse):
    mouse.at = (500, 0)
    mouse.click()
    mouse.start_drag()
    assert mouse.pressed_at[1][1] >= 3


def test_other_drags_are_pressed_exactly_where_the_pointer_is(mouse):
    mouse.start_drag()
    mouse.click()
    mouse.now += 3
    mouse.start_drag()
    mouse.click()
    mouse.at = (560, 300)
    mouse.start_drag()
    assert mouse.pressed_at == [(500, 300), (500, 300), (500, 300), (500, 300), (560, 300)]
