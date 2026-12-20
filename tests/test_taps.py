"""Taps, clicks and drags. Timings and finger gaps come from recordings of a real hand."""

from dataclasses import replace

import numpy as np
import pytest

from tests.hands import features
from wisp.config import Settings
from wisp.gestures import Action, GestureMachine, State

CLICK, RIGHT = Action.CLICK, Action.RIGHT_CLICK
DOWN, UP = Action.LEFT_DOWN, Action.LEFT_UP
OPEN, CLOSED = 0.6, 0.12
TAP, GAP = 0.4, 0.14  # a natural tap takes 0.15 to 0.65 s


class Script:
    def __init__(self, fps=30, **settings):
        # Dragging at once keeps these tests short. tests/test_scroll.py has the hold before it.
        settings = Settings(**{"drag_hold_ms": 1, **settings})
        self.machine, self.step, self.now, self.log = GestureMachine(settings), 1 / fps, 0.0, []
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


# Taps


@pytest.mark.parametrize("seconds", [0.14, 0.3, 0.46, 0.66, 0.76])
def test_quick_and_slow_taps_both_click(script, seconds):
    script.tap(seconds).hold(1)
    assert script.actions == [CLICK]


def test_a_click_comes_right_after_the_release(real):
    real.tap()
    released = real.now
    real.hold(0.5)
    assert real.log[0][0] - released < 0.05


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


@pytest.mark.parametrize("frames", [
    (33, 32, 9, 9, 10, 25, 42, 41, 31, 30, 12, 11, 12, 12, 25, 34, 32, 39, 42, 43, 46, 47, 52, 54),
    (55, 56, 20, 12, 13, 12, 36, 34, 31, 12, 12, 13, 13, 13, 11, 11, 10, 12, 10, 10, 11, 15, 15, 37, 52, 51),
    (52, 54, 14, 11, 11, 23, 22, 36, 15, 13, 13, 12, 11, 10, 11, 12, 11, 11, 12, 11, 11, 12, 26, 26, 46, 45, 60),
    (50, 17, 17, 14, 22, 23, 29, 12, 14, 13, 13, 13, 11, 11, 11, 11, 11, 10, 12, 15, 15, 36, 38, 53, 61, 60, 64),
    (52, 55, 18, 12, 11, 11, 27, 28, 39, 20, 20, 12, 12, 12, 12, 11, 12, 12, 11, 12, 12, 11, 13, 25, 25, 39, 49),
])  # fmt: skip
def test_real_double_taps_that_barely_open(real, frames):
    real.gaps(*frames).hold(0.8)
    assert real.actions == [CLICK, CLICK]


@pytest.mark.parametrize(("rest", "closed"), [(60, 12), (40, 13), (31, 14), (28, 12), (33, 20)])
def test_tapping_on_and_on_without_opening_the_hand(real, rest, closed):
    """The fingers often rest barely apart. Every tap still has to count."""
    real.gaps(rest, rest, rest)
    for _ in range(12):
        real.gaps(*[closed] * 4, *[rest] * 4)
    assert real.actions == [CLICK] * 12


def test_real_taps_from_a_nearly_closed_hand(real):
    real.gaps(34, 35, 34, 34, 34, 33, 30, 30, 22, 18, 17, 20, 28, 28, 28, 17, 16, 17, 18, 28, 29, 30)
    real.gaps(32, 33, 33, 31, 23, 22, 18, 21, 23, 32, 30, 26, 27)
    assert real.actions == [CLICK] * 3


def test_a_single_tap_can_turn_into_a_double_tap_at_any_time(script):
    for pause in (0.14, 0.3, 0.6, 1.0):
        script.log.clear()
        script.tap(0.3).hold(pause).tap(0.2).hold(0.14).tap(0.2).hold(0.5)
        assert script.actions == [CLICK] * 3, pause


def test_a_hand_resting_loosely_does_not_click(real):
    rng = np.random.default_rng(4)
    for level in (30, 26, 22, 18):
        real.gaps(60, 50, 40, 30)
        real.gaps(*np.linspace(30, level, 20), *(level + rng.normal(0, 1.5, 90)))
        real.gaps(40, 60, 60)
    assert real.actions == []


def test_fingers_that_settle_while_closing_are_still_a_tap(real):
    """Closing the pinch shifts the fingertips a little. Only later movement counts."""
    for i, gap in enumerate((55, 22, 14, 12, 12, 12, 12, 12, 40, 55)):
        shift = 0.5 + min(i, 3) * 0.008
        real._send(features(gap / 100, grip=(shift, 0.5)))
    real.hold(0.3)
    assert real.actions == [CLICK]


# Moves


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


def test_tapping_and_then_moving_is_a_click_and_a_move(script):
    script.tap().hold(0.6).hold(0.6, CLOSED, to=0.7)
    assert script.state is State.MOVE
    assert script.actions == [CLICK]


def test_tapping_right_after_a_move_clicks(real):
    real.hold(0.5, CLOSED, to=0.6).gaps(22, 21, 35, 36, 39, 22, 11, 12, 13, 12, 13, 12, 13, 29, 34, 35, 36)
    assert real.actions == [CLICK]


def test_fingers_that_drift_open_during_a_move_can_tap_again(real):
    """Recorded: after a move the hand rested at 0.28 and went on tapping."""
    real.hold(0.5, CLOSED, to=0.6).gaps(*np.linspace(13, 28, 25), *[28] * 6)
    real.gaps(13, 13, 15, 24, 30, 30, 32, 31, 22, 13, 13, 24, 26, 27)
    assert real.actions == [CLICK, CLICK]


def test_gripping_again_right_after_a_move_carries_on_quickly(real):
    real.hold(0.5, CLOSED, to=0.6).gaps(40, 42, 41, 40)
    assert real.state is State.HOVER
    for i in range(1, 4):
        real._send(features(CLOSED, (0.6 + 0.007 * i, 0.5)))
    assert real.state is State.MOVE


WOBBLE = (19, 20, 20, 21, 27, 30, 36, 21, 22, 43, 20, 18, 17, 15, 11, 21, 18, 46, 20, 24, 18, 23)


def test_a_loose_pinch_does_not_turn_a_move_into_clicks(real):
    real.hold(0.5, 0.19, to=0.6)  # loose from the start, as in the recording
    for _ in range(3):
        real.gaps(*WOBBLE)
    assert real.state is State.MOVE
    real.hold(1)
    assert real.actions == []


def test_letting_go_ends_a_move_within_a_tenth_of_a_second(real):
    real.hold(0.4, CLOSED, to=0.6).gaps(70)
    assert real.machine.is_opening  # which already holds the pointer still
    real.gaps(70, 70)
    assert real.state is State.HOVER


def test_opening_just_a_little_also_ends_a_move(real):
    real.hold(0.5, CLOSED, to=0.6).gaps(*[28] * 5)
    assert real.state is State.HOVER


def test_a_tracking_spike_does_not_break_a_move(real):
    real.hold(0.4, CLOSED, to=0.6).gaps(23, 21, 61, 18, 18)
    assert real.state is State.MOVE


def test_a_drag_survives_even_longer_spikes(real):
    """Dropping something halfway is worse than a short hiccup in a move."""
    real.hold(0.4, middle=CLOSED, to=0.6)
    for gap in (0.18, 0.15, 0.56, 0.51, 0.25, 0.18):
        real.hold(real.step, middle=gap)
    assert real.state is State.DRAG
    assert real.actions == [DOWN]


def test_the_machine_says_when_the_fingers_started_to_open(real):
    real.hold(0.4, CLOSED, to=0.6)
    last_closed = real.now
    real.gaps(24, 30, 37, 41, 44)
    assert real.state is State.HOVER
    assert real.machine.opened_at == pytest.approx(last_closed + 1 / 30, abs=0.04)


# Middle finger: right-click and drag


@pytest.mark.parametrize("seconds", [0.14, 0.3, 0.46, 0.7])
def test_a_middle_finger_tap_is_a_right_click(script, seconds):
    script.hold(seconds, middle=0.15).hold(1)
    assert script.actions == [RIGHT]


@pytest.mark.parametrize(("index", "middle"), [(0.31, 0.21), (0.37, 0.19), (0.52, 0.16)])
def test_real_right_taps_with_the_index_finger_close_by(script, index, middle):
    script.hold(0.3, index, middle=middle).hold(1)
    assert script.actions == [RIGHT]


def test_a_real_right_tap_where_both_fingers_come_close_at_first(real):
    index = (49, 48, 47, 46, 45, 43, 38, 39, 29, 31, 31, 32, 33, 33, 36, 40, 39, 39, 39)
    middle = (56, 53, 51, 48, 49, 41, 36, 34, 24, 23, 21, 23, 25, 23, 30, 34, 35, 35, 37)
    for i, m in zip(index, middle):
        real.hold(real.step, i / 100, middle=m / 100)
    assert real.actions == [RIGHT]


def both(real, pairs, to=None):
    """One frame per pair of index and middle gaps, in hundredths."""
    for i, (index, middle) in enumerate(pairs, 1):
        x = 0.5 + ((to - 0.5) * i / len(pairs) if to else 0)
        real._send(features(index / 100, (x, 0.5), middle=middle / 100))
    return real


SIDE_ON_MIDDLE = [(48, 50), (36, 30), (32, 18), (31, 17), (16, 21), (30, 18), (19, 20), (31, 16), (30, 17), (32, 18)]
SIDE_ON_INDEX = [(50, 60), (30, 45), (18, 30), (17, 31), (22, 16), (18, 29), (17, 30), (21, 19), (18, 31), (17, 30)]


def test_a_side_on_middle_tap_is_a_right_click_even_if_the_index_looks_closer_for_a_moment(real):
    both(real, SIDE_ON_MIDDLE + [(48, 40), (52, 48), (55, 52)])
    assert real.actions == [RIGHT]


def test_a_side_on_index_tap_is_a_click_even_if_the_middle_looks_closer_for_a_moment(real):
    both(real, SIDE_ON_INDEX + [(38, 48), (50, 60), (55, 62)])
    assert real.actions == [CLICK]


def test_a_side_on_middle_pinch_drags_and_never_turns_into_a_move(real):
    both(real, SIDE_ON_MIDDLE[:7])
    both(real, [(31, 17), (17, 21), (18, 22), (19, 20), (30, 17), (16, 22), (30, 18)] * 4, to=0.8)
    assert real.state is State.DRAG
    assert State.MOVE not in real.states
    both(real, [(60, 60)] * 6)
    assert real.actions == [DOWN, UP]


def test_a_side_on_index_pinch_moves_and_never_turns_into_a_drag(real):
    both(real, SIDE_ON_INDEX[:7])
    both(real, [(18, 30), (24, 16), (22, 15), (18, 31), (20, 17), (17, 30)] * 4, to=0.8)
    assert real.state is State.MOVE
    both(real, [(60, 60)] * 6)
    assert real.actions == []


def test_an_unclear_pinch_waits_for_more_evidence_before_moving(real):
    """Recorded: the index looked closer for the first two frames only."""
    both(real, [(50, 55), (21, 24), (23, 25), (30, 20), (31, 19), (30, 18), (32, 18), (31, 17), (30, 18)], to=0.7)
    assert real.state is State.DRAG
    assert State.MOVE not in real.states


def test_a_clear_pinch_does_not_wait(real):
    both(real, [(50, 80), (14, 70), (13, 70), (13, 70), (13, 70)], to=0.6)
    assert real.state is State.MOVE


def test_changing_fingers_without_opening_the_hand(real):
    """Recorded: sliding the thumb from the index to the middle finger."""
    both(real, [(60, 80)] + [(14, 60)] * 10, to=0.7)
    assert real.state is State.MOVE
    for i in range(14):
        real._send(features(0.5, (0.7 + 0.01 * i, 0.5), middle=0.15))
    assert real.state is State.DRAG
    assert real.actions == [DOWN]
    for i in range(14):
        real._send(features(0.14, (0.84 + 0.01 * i, 0.5), middle=0.6))
    assert real.state is State.MOVE
    assert real.actions == [DOWN, UP]


def test_a_middle_finger_pinch_that_moves_is_a_drag(script):
    script.hold(0.6, middle=CLOSED, to=0.7)
    assert script.state is State.DRAG
    assert script.actions == [DOWN]
    script.hold(0.6)
    assert script.actions == [DOWN, UP]


def test_a_drag_starts_as_soon_as_the_hand_moves(real):
    began = real.now
    real.hold(0.5, middle=CLOSED, to=0.7)
    assert real.log[0][0] - began < 0.15


def test_a_long_still_middle_pinch_holds_the_button(script):
    script.hold(1.2, middle=CLOSED)
    assert script.state is State.DRAG
    script.hold(0.6)
    assert script.actions == [DOWN, UP]


def test_a_loose_middle_pinch_does_not_drop_a_drag(real):
    real.hold(0.3, middle=CLOSED, to=0.6)
    for _ in range(3):
        for gap in WOBBLE:
            real.hold(real.step, middle=gap / 100)
    assert real.state is State.DRAG
    assert real.actions == [DOWN]


def test_the_index_finger_touching_during_a_drag_changes_nothing(real):
    real.hold(0.4, middle=CLOSED, to=0.6).hold(0.3, 0.15, middle=CLOSED).hold(0.3, middle=CLOSED)
    assert real.state is State.DRAG
    real.hold(0.5)
    assert real.actions == [DOWN, UP]


def test_pointing_with_the_thumb_on_the_middle_finger_does_nothing(script):
    script.hold(TAP, middle=0.21, middle_curled=True).hold(1)
    script.hold(TAP, middle=0.15, middle_curled=True, to=0.7).hold(1)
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


# Losing the hand


def test_losing_the_hand_in_a_tap_is_not_a_click(script):
    script.tap(0.14).gone(0.14).hold(1)
    script.tap(0.14).gone(1)
    assert script.actions == []


def test_a_drag_survives_a_gap_of_a_third_of_a_second(script):
    script.hold(0.5, middle=CLOSED, to=0.7).gone(0.34).hold(0.3, middle=CLOSED)
    assert script.state is State.DRAG
    assert script.actions == [DOWN]
    script.gone(0.7)
    assert script.actions == [DOWN, UP]


@pytest.mark.parametrize("poses", [
    [], [dict(pinch=CLOSED)], [dict(pinch=CLOSED, to=0.7)], [dict(middle=CLOSED)], [dict(middle=CLOSED, to=0.7)],
])  # fmt: skip
def test_no_button_is_left_down_whenever_the_hand_vanishes(script, poses):
    for pose in poses:
        script.hold(0.5, **pose)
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
    assert Script().hold(TAP, middle=CLOSED).hold(1).actions == []


def test_no_click_with_fingertips_outside_the_picture(script):
    script.tap(in_view=False).hold(1)
    script.hold(0.1, CLOSED).hold(0.1, CLOSED, in_view=False).hold(1)
    script.hold(TAP, middle=CLOSED, in_view=False).hold(1)
    assert script.actions == []


def test_a_fist_does_not_click(script):
    script.hold(TAP, 0.2, curled=True).hold(1)
    script.hold(TAP, 0.12, middle=0.12, curled=True, middle_curled=True).hold(1)
    assert script.actions == []


def test_letting_go_during_a_drag_releases_the_button(script):
    script.hold(0.5, middle=CLOSED, to=0.7)
    script.machine.let_go(script.now)
    assert script.machine.take_actions() == [UP]
    script.hold(0.5, middle=CLOSED, to=0.7)
    assert script.actions == [DOWN]


def votes(script, *values):
    """One frame per vote of a tap, then an open hand."""
    for which in values:
        script._send(replace(features(CLOSED, middle=CLOSED), which=which))
    return script.hold(0.5)


def test_an_unclear_tap_right_clicks():
    """Recorded between right-clicks, with the hand far away. A wrong left click does more harm."""
    assert votes(Script().hold(0.6), 0.1, 0.3, 0.3, 0.1).actions == [RIGHT]


def test_a_fairly_clear_index_tap_still_clicks():
    assert votes(Script().hold(0.6), 0.4, 0.4, 0.6, 0.7, 0.7).actions == [CLICK]
