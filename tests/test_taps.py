"""Taps and drags. Timings and finger gaps come from recordings of a real hand."""

import pytest

from tests.hands import features
from wisp.config import Settings
from wisp.gestures import Action, GestureMachine, State

CLICK, DOUBLE, RIGHT = Action.CLICK, Action.DOUBLE_CLICK, Action.RIGHT_CLICK
DOWN, UP = Action.LEFT_DOWN, Action.LEFT_UP
OPEN, CLOSED = 0.6, 0.12
TAP, GAP = 0.4, 0.14  # a natural tap takes 0.15 to 0.65 s


class Script:
    def __init__(self, fps=30, **settings):
        self.machine, self.step, self.now, self.log = GestureMachine(Settings(**settings)), 1 / fps, 0.0, []
        self.states = []

    def hold(self, seconds, pinch=OPEN, to=None, **pose):
        frames = max(1, round(seconds / self.step))
        for i in range(1, frames + 1):
            x = 0.5 + ((to - 0.5) * i / frames if to else 0)
            self._send(features(pinch, (x, 0.5), **pose))
        return self

    def gaps(self, *values, to=None, **pose):
        """One frame per finger gap, in hundredths of a hand size."""
        for i, v in enumerate(values, 1):
            x = 0.5 + ((to - 0.5) * i / len(values) if to else 0)
            self._send(features(v / 100, (x, 0.5), **pose))
        return self

    def gone(self, seconds):
        for _ in range(max(1, round(seconds / self.step))):
            self._send(None)
        return self

    def tap(self, seconds=TAP, **pose):
        return self.hold(seconds, CLOSED, **pose)

    def _send(self, seen):
        self.now += self.step
        self.state = self.machine.update(self.now, seen, "Right" if seen else None)
        self.states.append(self.state)
        self.log += [(self.now, a) for a in self.machine.take_actions()]

    @property
    def actions(self):
        return [a for _, a in self.log]


@pytest.fixture(params=[15, 30])
def script(request):
    return Script(request.param).hold(0.6)


@pytest.fixture
def real():
    return Script(30).hold(0.6)


# Single taps


@pytest.mark.parametrize("seconds", [0.14, 0.3, 0.46, 0.66, 0.76])
def test_quick_and_slow_taps_both_click(script, seconds):
    script.tap(seconds).hold(1)
    assert script.actions == [CLICK]


def test_a_click_follows_the_tap_within_a_third_of_a_second(script):
    script.tap()
    released = script.now
    script.hold(1)
    assert script.log[0][0] - released < 0.34


def test_real_single_taps(real):
    real.gaps(38, 39, 37, 22, 22, 14, 12, 12, 13, 13, 14, 12, 12, 12, 14, 35, 31, 41, 44, 44, 44, 44, 43, 43).hold(0.6)
    real.gaps(54, 50, 50, 27, 16, 14, 14, 14, 13, 13, 14, 14, 14, 14, 14, 13, 13, 13, 13, 16, 15, 32, 32, 51, 59).hold(0.6)
    assert real.actions == [CLICK, CLICK]


def test_a_still_pinch_that_lasts_too_long_is_nothing(script):
    script.hold(3, CLOSED).hold(1)
    assert script.actions == []


def test_a_one_frame_blip_is_not_a_tap(real):
    real.gaps(60, 60, 20, 60, 60).hold(1)
    assert real.actions == []


# Double taps


def test_two_taps_are_a_double_click_at_any_speed(script):
    for first, second in ((0.14, 0.2), (0.3, 0.3), (0.2, 0.6), (0.6, 0.7)):
        script.log.clear()
        script.tap(first).hold(GAP).tap(second).hold(1)
        assert script.actions == [DOUBLE], (first, second)


@pytest.mark.parametrize("frames", [
    (33, 32, 9, 9, 10, 25, 42, 41, 31, 30, 12, 11, 12, 12, 25, 34, 32, 39, 42, 43, 46, 47, 52, 54),
    (55, 56, 20, 12, 13, 12, 36, 34, 31, 12, 12, 13, 13, 13, 11, 11, 10, 12, 10, 10, 11, 15, 15, 37, 52, 51),
    (52, 54, 14, 11, 11, 23, 22, 36, 15, 13, 13, 12, 11, 10, 11, 12, 11, 11, 12, 11, 11, 12, 26, 26, 46, 45, 60),
    (50, 17, 17, 14, 22, 23, 29, 12, 14, 13, 13, 13, 11, 11, 11, 11, 11, 10, 12, 15, 15, 36, 38, 53, 61, 60, 64),
    (52, 55, 18, 12, 11, 11, 27, 28, 39, 20, 20, 12, 12, 12, 12, 11, 12, 12, 11, 12, 12, 11, 13, 25, 25, 39, 49),
])  # fmt: skip
def test_real_double_taps_that_barely_open(real, frames):
    real.gaps(*frames).hold(0.8)
    assert real.actions == [DOUBLE]


def test_two_separate_taps_are_two_clicks(script):
    script.tap().hold(0.5).tap().hold(1)
    assert script.actions == [CLICK, CLICK]


# Moves and drags


def test_moving_while_pinched_never_clicks(script):
    script.hold(0.7, CLOSED, to=0.6).hold(1)
    assert script.actions == []


def test_a_quick_nudge_is_a_move_and_not_a_click(script):
    script.hold(0.2, CLOSED, to=0.55).hold(1)
    assert script.actions == []
    assert State.MOVE in script.states


def test_waiting_before_moving_is_still_a_move(script):
    script.hold(3, CLOSED).hold(0.5, CLOSED, to=0.6)
    assert script.state is State.MOVE
    script.hold(1)
    assert script.actions == []


def test_tap_then_pinch_and_move_is_one_clean_drag(script):
    script.tap().hold(GAP).hold(0.6, CLOSED, to=0.7)
    assert script.state is State.DRAG
    assert script.actions == [DOWN]
    script.hold(0.6)
    assert script.actions == [DOWN, UP]


def test_a_drag_starts_as_soon_as_the_hand_moves(real):
    real.tap().hold(GAP)
    began = real.now
    real.hold(0.5, CLOSED, to=0.7)
    assert real.log[0][0] - began < 0.15


def test_tap_then_a_long_still_pinch_holds_the_button(script):
    script.tap().hold(GAP).hold(1.2, CLOSED)
    assert script.state is State.DRAG
    script.hold(0.6)
    assert script.actions == [DOWN, UP]


WOBBLE = (19, 20, 20, 21, 27, 30, 36, 21, 22, 43, 20, 18, 17, 15, 11, 21, 18, 46, 20, 24, 18, 23)


def test_a_loose_pinch_does_not_drop_a_drag(real):
    real.tap().hold(GAP).hold(0.3, CLOSED, to=0.6)
    for _ in range(3):
        real.gaps(*WOBBLE)
    assert real.state is State.DRAG
    assert real.actions == [DOWN]


def test_a_loose_pinch_does_not_turn_a_move_into_clicks(real):
    real.hold(0.3, CLOSED, to=0.6)
    for _ in range(3):
        real.gaps(*WOBBLE)
    real.hold(1)
    assert real.actions == []


def test_a_wobble_right_after_a_move_is_not_a_tap(real):
    real.hold(0.4, CLOSED, to=0.6).gaps(40, 45, 48, 20, 18, 18, 55).hold(1)
    assert real.actions == []


def test_letting_go_ends_a_move_within_a_tenth_of_a_second(real):
    real.hold(0.4, CLOSED, to=0.6).gaps(70)
    assert real.machine.is_opening  # which already holds the pointer still
    real.gaps(70, 70)
    assert real.state is State.HOVER


@pytest.mark.parametrize("spike", [(23, 21, 61, 18, 18), (18, 15, 56, 51, 25, 18)])
def test_a_tracking_spike_does_not_break_a_move(real, spike):
    real.hold(0.4, CLOSED, to=0.6).gaps(*spike)
    assert real.state is State.MOVE


def test_the_machine_says_when_the_fingers_started_to_open(real):
    real.hold(0.4, CLOSED, to=0.6)
    last_closed = real.now
    real.gaps(24, 30, 37, 41, 44)
    assert real.state is State.HOVER
    assert real.machine.opened_at == pytest.approx(last_closed + 1 / 30, abs=0.04)


# Losing the hand


def test_losing_the_hand_in_a_tap_is_not_a_click(script):
    script.tap(0.14).gone(0.14).hold(1)
    script.tap(0.14).gone(1)
    assert script.actions == []


def test_a_finished_tap_still_clicks_if_the_hand_then_leaves(script):
    script.tap().hold(0.14).gone(1)
    assert script.actions == [CLICK]


def test_a_drag_survives_a_gap_of_a_third_of_a_second(script):
    script.tap().hold(GAP).hold(0.5, CLOSED, to=0.7).gone(0.34).hold(0.3, CLOSED)
    assert script.state is State.DRAG
    assert script.actions == [DOWN]
    script.gone(0.7)
    assert script.actions == [DOWN, UP]


@pytest.mark.parametrize("poses", [
    [], [(TAP, CLOSED)], [(TAP, CLOSED), (0.1, OPEN)], [(TAP, CLOSED), (GAP, OPEN), (0.1, CLOSED)],
    [(TAP, CLOSED), (GAP, OPEN), (1.5, CLOSED)], [(1.5, CLOSED)],
])  # fmt: skip
def test_no_button_is_left_down_whenever_the_hand_vanishes(script, poses):
    for seconds, pinch in poses:
        script.hold(seconds, pinch)
    script.gone(1.5)
    assert script.actions.count(DOWN) == script.actions.count(UP)
    assert script.state is State.NO_HAND


# Entering, leaving and wrong shapes


@pytest.mark.parametrize("fps", [15, 30])
def test_no_click_right_after_a_hand_appears(fps):
    script = Script(fps).hold(0.14).tap().hold(1)
    assert script.actions == []
    script.tap().hold(1)
    assert script.actions == [CLICK]


def test_a_hand_that_enters_pinched_does_not_click_when_it_opens():
    assert Script().tap().hold(1).actions == []


def test_no_click_with_fingertips_outside_the_picture(script):
    script.tap(in_view=False).hold(1)
    script.hold(0.1, CLOSED).hold(0.1, CLOSED, in_view=False).hold(1)
    script.tap(middle=CLOSED, in_view=False).hold(1)
    assert script.actions == []


def test_a_fist_does_not_click(script):
    script.hold(TAP, 0.2, curled=True).hold(1)
    assert script.actions == []


# Right click


@pytest.mark.parametrize("seconds", [0.14, 0.3, 0.46, 0.7])
def test_a_middle_finger_tap_is_a_right_click(script, seconds):
    script.hold(seconds, middle=0.18).hold(1)
    assert script.actions == [RIGHT]


@pytest.mark.parametrize(("index", "middle"), [(0.31, 0.21), (0.37, 0.19), (0.52, 0.16)])
def test_real_right_taps_with_the_index_finger_close_by(script, index, middle):
    script.hold(0.3, index, middle=middle).hold(1)
    assert script.actions == [RIGHT]


def test_a_moving_or_endless_middle_pinch_does_nothing(script):
    script.hold(0.4, middle=CLOSED, to=0.6).hold(1)
    script.hold(2, middle=CLOSED).hold(1)
    assert script.actions == []


def test_pointing_with_the_thumb_on_the_middle_finger_does_nothing(script):
    script.hold(TAP, middle=0.21, middle_curled=True).hold(1)
    assert script.actions == []


def test_all_three_fingers_together_are_one_left_click(script):
    script.tap(middle=CLOSED).hold(1)
    assert script.actions == [CLICK]


def test_a_middle_finger_that_lets_go_late_is_not_a_right_click(script):
    script.tap(middle=CLOSED).hold(0.14, middle=CLOSED).hold(1)
    assert script.actions == [CLICK]


def test_a_middle_finger_that_lands_first_is_still_a_left_click(script):
    script.hold(0.07, middle=CLOSED).hold(0.3, CLOSED, middle=CLOSED).hold(1)
    assert script.actions == [CLICK]


def test_letting_go_during_a_drag_releases_the_button(script):
    script.tap().hold(GAP).hold(0.5, CLOSED, to=0.7)
    script.machine.let_go(script.now)
    assert script.machine.take_actions() == [UP]
