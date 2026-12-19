import pytest

from tests.hands import features
from wisp.config import Settings
from wisp.gestures import GestureMachine, State

OPEN, CLOSED = 0.8, 0.1


class Script:
    """Feeds a machine one steady pose at a time."""

    def __init__(self, fps=30, **settings):
        self.machine, self.step, self.now, self.seen = GestureMachine(Settings(**settings)), 1 / fps, 0.0, []

    def hold(self, seconds, pinch=OPEN, at=(0.5, 0.5), to=None, side="Right", curled=False):
        frames = max(1, round(seconds / self.step))
        for i in range(1, frames + 1):
            x = at[0] + ((to[0] - at[0]) * i / frames if to else 0)
            self.now += self.step
            self.seen.append(self.machine.update(self.now, features(pinch, (x, at[1]), curled=curled), side))
        return self.seen[-1]

    def gone(self, seconds):
        for _ in range(max(1, round(seconds / self.step))):
            self.now += self.step
            self.seen.append(self.machine.update(self.now, None, None))
        return self.seen[-1]

    def ready(self):
        assert self.hold(0.5) is State.HOVER
        self.seen.clear()
        return self


@pytest.fixture(params=[15, 30])
def script(request):
    return Script(request.param)


def test_a_new_hand_is_ready_almost_at_once(script):
    assert script.hold(0.04) is State.ARMING
    assert script.hold(0.14) is State.HOVER


def test_pinching_before_ready_works_without_opening_again(script):
    """Nobody should have to wait for Wisp, so an early pinch counts as soon as it can."""
    assert script.hold(0.1) is State.ARMING
    script.hold(0.14, pinch=CLOSED)
    assert script.hold(0.2, pinch=CLOSED, to=(0.6, 0.5)) is State.MOVE


def test_a_hand_that_enters_pinched_must_open_first(script):
    assert script.hold(2, pinch=CLOSED) is State.ARMING
    assert script.hold(0.5) is State.HOVER


def test_moving_while_pinched_moves(script):
    script.ready().hold(0.07, pinch=CLOSED)
    assert script.seen[-1] is State.PRESSED
    assert script.hold(0.14, pinch=CLOSED, to=(0.6, 0.5)) is State.MOVE
    assert script.hold(0.14) is State.HOVER


def test_a_still_pinch_waits_until_the_hand_moves(script):
    script.ready().hold(5, pinch=CLOSED)
    assert set(script.seen) == {State.PRESSED}
    script.hold(1, pinch=CLOSED, to=(0.8, 0.5))
    assert set(script.seen) == {State.PRESSED, State.MOVE}


def moving(script):
    script.ready().hold(0.5, pinch=CLOSED, to=(0.6, 0.5))
    assert script.seen[-1] is State.MOVE
    return script


def test_small_changes_in_the_finger_gap_do_not_flicker(script):
    script.ready()
    for pinch in (0.30, 0.26, 0.34, 0.27) * 5:
        assert script.hold(0.04, pinch=pinch) is State.HOVER
    script.hold(0.5, pinch=CLOSED, to=(0.6, 0.5))
    script.seen.clear()
    for pinch in (0.30, 0.26, 0.34, 0.27) * 5:
        script.hold(0.04, pinch=pinch, at=(0.6, 0.5))
    changes = sum(a is not b for a, b in zip(script.seen, script.seen[1:]))
    assert script.seen[-1] is State.HOVER
    assert changes == 1


def test_a_short_gap_resumes_the_move(script):
    moving(script)
    assert script.gone(0.3) is State.LOST
    assert script.hold(0.04, pinch=CLOSED) is State.MOVE


def test_a_long_gap_starts_again(script):
    moving(script)
    assert script.gone(0.6) is State.NO_HAND
    assert script.hold(1, pinch=CLOSED) is State.ARMING


def test_coming_back_open_after_a_gap_just_ends_the_move(script):
    moving(script)
    script.gone(0.2)
    assert script.hold(0.14) is State.HOVER


def test_the_other_hand_is_ignored(script):
    script.machine.settings = Settings(hand="right")
    assert script.hold(2, side="Left") is State.NO_HAND


def test_either_hand_works_by_default():
    assert Script().hold(1, side="Left") is State.HOVER
    assert Script().hold(1, side="Right") is State.HOVER
    assert Script(hand="left").hold(1, side="Left") is State.HOVER


def test_one_wrong_label_does_not_interrupt_a_move(script):
    moving(script)
    assert script.hold(0.04, pinch=CLOSED, side="Left") is State.MOVE


def test_a_fist_never_presses(script):
    script.ready().hold(1, pinch=0.2, curled=True)
    assert set(script.seen) == {State.HOVER}


def test_curling_up_in_the_middle_of_a_move_does_not_drop_it(script):
    moving(script)
    assert script.hold(0.3, pinch=CLOSED, curled=True) is State.MOVE
