import pytest

from tests.hands import features
from wisp.config import Settings
from wisp.gestures import Action, GestureMachine, State

OPEN, CLOSED = 0.8, 0.1
DOWN, UP, RIGHT = Action.LEFT_DOWN, Action.LEFT_UP, Action.RIGHT_CLICK
TAP, GAP = 0.13, 0.13


class Script:
    def __init__(self, fps, **settings):
        self.settings = Settings(**settings)
        self.machine, self.step, self.now, self.log = GestureMachine(self.settings), 1 / fps, 0.0, []

    def hold(self, seconds, pinch=OPEN, to=None, **pose):
        frames = max(1, round(seconds / self.step))
        for i in range(1, frames + 1):
            x = 0.5 + ((to - 0.5) * i / frames if to else 0)
            self._send(features(pinch, (x, 0.5), **pose))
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
        self.log += [(self.now, a) for a in self.machine.take_actions()]

    @property
    def actions(self):
        return [a for _, a in self.log]


@pytest.fixture(params=[15, 30])
def script(request):
    return Script(request.param).hold(0.6)


def test_a_tap_is_one_click(script):
    script.tap().hold(1)
    assert script.actions == [DOWN, UP]
    assert script.log[1][0] - script.log[0][0] == pytest.approx(0.25, abs=0.08)


def test_the_click_starts_when_the_tap_is_released(script):
    script.tap()
    assert script.actions == []
    script.hold(0.07)
    assert script.actions == [DOWN]


def test_two_taps_are_a_double_click(script):
    script.tap().hold(GAP).tap().hold(1)
    assert script.actions == [DOWN, UP, DOWN, UP]


def test_two_slow_taps_are_two_clicks(script):
    script.tap().hold(0.5).tap().hold(1)
    assert script.actions == [DOWN, UP, DOWN, UP]
    assert script.log[2][0] - script.log[0][0] > 0.5


def test_tap_then_hold_and_move_is_one_clean_drag(script):
    script.tap().hold(GAP).hold(1, CLOSED, to=0.8)
    assert script.state is State.DRAG
    assert script.actions == [DOWN]
    script.hold(0.5)
    assert script.actions == [DOWN, UP]


def test_tap_then_hold_still_is_also_a_drag(script):
    script.tap().hold(GAP).hold(1, CLOSED)
    assert script.state is State.DRAG


def test_holding_a_first_pinch_never_clicks(script):
    script.hold(5, CLOSED).hold(0.5, CLOSED, to=0.7).hold(1)
    assert script.actions == []


def test_a_quick_nudge_is_a_move_and_not_a_click(script):
    script.hold(TAP, CLOSED, to=0.6).hold(1)
    assert script.actions == []


def test_every_allowed_double_tap_fits_the_windows_limit():
    for fps in (15, 24, 30, 60):
        s = Settings()
        for tap_ms in range(40, 200, 20):
            for gap_ms in range(40, 250, 20):
                script = Script(fps).hold(0.6).tap(tap_ms / 1000).hold(gap_ms / 1000).tap(tap_ms / 1000).hold(1)
                if script.actions == [DOWN, UP, DOWN, UP] and script.log[1][0] == script.log[2][0]:
                    assert script.log[2][0] - script.log[0][0] <= (s.second_pinch_ms + s.tap_max_ms) / 1000 + 1e-6


def test_losing_the_hand_in_a_tap_is_not_a_click(script):
    script.tap(0.07).gone(0.07).hold(1)
    assert script.actions == []
    script.tap(0.07).gone(1)
    assert script.actions == []


def test_a_finished_tap_still_clicks_if_the_hand_then_leaves(script):
    script.tap().hold(0.07).gone(1)
    assert script.actions == [DOWN, UP]


def test_a_drag_survives_a_short_gap_but_not_a_long_one(script):
    script.tap().hold(GAP).hold(0.5, CLOSED).gone(0.1).hold(0.2, CLOSED)
    assert script.state is State.DRAG
    assert script.actions == [DOWN]
    script.gone(0.25)
    assert script.actions == [DOWN, UP]


@pytest.mark.parametrize("poses", [
    [], [(TAP, CLOSED)], [(TAP, CLOSED), (0.07, OPEN)], [(TAP, CLOSED), (GAP, OPEN), (0.07, CLOSED)],
    [(TAP, CLOSED), (GAP, OPEN), (1, CLOSED)], [(1, CLOSED)],
])  # fmt: skip
def test_no_button_is_left_down_whenever_the_hand_vanishes(script, poses):
    for seconds, pinch in poses:
        script.hold(seconds, pinch)
    script.gone(1)
    assert script.actions.count(DOWN) == script.actions.count(UP)
    assert script.state is State.NO_HAND


@pytest.mark.parametrize("fps", [15, 30])
def test_no_click_right_after_a_hand_appears(fps):
    script = Script(fps).hold(0.1).tap().hold(1)
    assert script.actions == []
    script.tap().hold(1)
    assert script.actions == [DOWN, UP]


def test_a_hand_that_enters_pinched_does_not_click_when_it_opens(fps=30):
    script = Script(fps).tap(0.1).hold(1)
    assert script.actions == []


def test_no_click_with_fingertips_outside_the_picture(script):
    script.tap(in_view=False).hold(1)
    script.hold(0.07, CLOSED).hold(0.07, CLOSED, in_view=False).hold(1)
    script.tap(middle=CLOSED, in_view=False).hold(1)
    assert script.actions == []


def test_pinch_values_between_the_limits_do_not_click(script):
    for pinch in (0.30, 0.26, 0.34, 0.27) * 5:
        script.hold(0.04, pinch)
    assert script.actions == []


def test_a_middle_finger_tap_is_a_right_click(script):
    script.hold(TAP, middle=CLOSED).hold(0.07)
    assert script.actions == [RIGHT]
    script.hold(1)
    assert script.actions == [RIGHT]


def test_a_slow_middle_pinch_does_nothing(script):
    script.hold(1, middle=CLOSED).hold(1)
    assert script.actions == []


def test_a_moving_middle_pinch_does_nothing(script):
    script.hold(TAP, middle=CLOSED, to=0.6).hold(1)
    assert script.actions == []


def test_pointing_with_the_thumb_on_the_middle_finger_does_nothing(script):
    script.hold(TAP, middle=0.21, middle_curled=True).hold(1)
    assert script.actions == []


def test_all_three_fingers_together_are_one_left_click(script):
    script.tap(middle=CLOSED).hold(1)
    assert script.actions == [DOWN, UP]


def test_a_middle_finger_that_lets_go_late_is_not_a_right_click(script):
    script.tap(middle=CLOSED).hold(0.07, middle=CLOSED).hold(1)
    assert script.actions == [DOWN, UP]


def test_a_middle_finger_that_lands_first_is_still_a_left_click(script):
    script.hold(0.04, middle=CLOSED).hold(0.1, CLOSED, middle=CLOSED).hold(1)
    assert script.actions == [DOWN, UP]


def test_letting_go_during_a_drag_releases_the_button(script):
    script.tap().hold(GAP).hold(0.5, CLOSED)
    script.machine.let_go(script.now)
    assert script.machine.take_actions() == [UP]
