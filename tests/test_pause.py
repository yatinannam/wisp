"""A fist held still pauses and resumes."""

import pytest

from tests.hands import fist, hand, open_hand
from tests.test_control import Play as BasePlay
from wisp.gestures import State


class Play(BasePlay):
    def show(self, pose, seconds, x=0.5, to_x=None, side="Right"):
        frames = round(seconds * 30)
        for i in range(1, frames + 1):
            self.send(pose((x + ((to_x - x) * i / frames if to_x else 0), 0.5), side=side))
        return self


def ready(**settings):
    return Play(**settings).show(open_hand, 0.5)


def paused():
    play = ready().show(fist, 1.2).show(open_hand, 0.5)
    assert play.controller.paused
    return play


def test_a_fist_held_for_a_second_and_opened_pauses():
    play = ready().show(fist, 1.2)
    assert not play.controller.paused
    assert play.controller.notice == "Open your hand to pause"
    play.show(open_hand, 0.3)
    assert play.controller.paused
    assert play.controller.state is State.PAUSED
    assert "fist" in play.controller.notice


def test_the_same_again_resumes():
    play = paused().show(fist, 1.2)
    assert play.controller.notice == "Open your hand to go on"
    play.show(open_hand, 0.3)
    assert not play.controller.paused
    assert play.controller.notice is None


@pytest.mark.parametrize("seconds", [0.3, 0.8, 3.5, 5])
def test_a_passing_or_resting_fist_does_nothing(seconds):
    """Recorded in normal use: up to 0.8 seconds in passing, and 4.3 seconds at rest."""
    play = ready().show(fist, seconds).show(open_hand, 0.5)
    assert not play.controller.paused
    assert play.mouse.events == []


def test_one_wrong_frame_does_not_matter():
    play = ready().show(fist, 0.6)
    play.send(open_hand())
    play.show(fist, 0.6)
    assert not play.controller.paused
    assert play.show(open_hand, 0.3).controller.paused


def test_a_moving_fist_does_not_count():
    assert not ready().show(fist, 1.5, x=0.3, to_x=0.7).show(open_hand, 0.5, x=0.7).controller.paused


def test_a_fist_that_leaves_the_picture_does_not_count():
    play = ready().show(fist, 1.5)
    for _ in range(30):
        play.send(None)
    assert not play.show(open_hand, 0.5).controller.paused


@pytest.mark.parametrize("seconds", [0.3, 0.6, 1.3])
def test_making_a_fist_never_clicks(seconds):
    play = ready().show(fist, seconds).show(open_hand, 1)
    assert play.mouse.events == []


@pytest.mark.parametrize("finger", [{"pinch": 0.1}, {"pinch": 1.0, "middle": 0.1}])
def test_a_fist_that_first_looks_like_a_pinch_never_clicks_or_drags(finger):
    play = Play()
    play.hold(0.5)
    play.hold(0.07, **finger)
    play.show(fist, 1.5).show(open_hand, 1)
    assert play.mouse.events == []


def test_nothing_reaches_the_mouse_while_paused():
    play = paused()
    play.hold(0.5)
    play.hold(0.15, pinch=0.1)
    play.hold(0.5)
    play.hold(0.5, pinch=0.1, to=0.7)
    play.hold(0.5, middle=0.1, to=0.3)
    play.hold(0.5)
    play.hold(1.2, middle=0.1)
    play.hold(0.5)
    for x in (0.2, 0.35, 0.5, 0.65, 0.8):
        play.send(open_hand((x, 0.5)))
    assert play.mouse.events == []


def test_everything_works_again_after_resuming():
    play = paused().show(fist, 1.2).show(open_hand, 0.5)
    play.hold(0.4)
    play.hold(0.15, pinch=0.1)
    play.hold(0.5)
    assert play.mouse.events == ["click"]


def test_pausing_during_a_drag_lets_go_of_the_button():
    play = Play(drag_hold_ms=1)
    play.hold(0.5)
    play.hold(0.5, middle=0.1, to=0.6)
    assert play.mouse.left_is_down
    play.controller.toggle_pause()
    assert not play.mouse.left_is_down
    play.hold(0.5, middle=0.1, x=0.6, to=0.7)
    assert not play.mouse.left_is_down
    assert play.mouse.events[-1] == "left up"


def test_a_pinch_held_while_resuming_must_open_first():
    play = paused()
    play.hold(0.5)
    play.hold(0.3, pinch=0.1)
    play.controller.toggle_pause()
    play.hold(0.5, pinch=0.1, to=0.8)
    assert play.mouse.events == []


def test_either_hand_can_resume():
    play = paused().show(open_hand, 0.5, side="Left", x=0.2).show(fist, 1.2, side="Left", x=0.2)
    play.show(open_hand, 0.3, side="Left", x=0.2)
    assert not play.controller.paused


def test_a_hand_that_is_not_used_cannot_pause():
    play = Play(hand="right").show(open_hand, 0.5, side="Left").show(fist, 1.5, side="Left").show(open_hand, 0.5, side="Left")
    assert not play.controller.paused


def test_it_can_be_turned_off():
    assert not ready(pause=False).show(fist, 2).show(open_hand, 0.5).controller.paused


def test_a_pinch_is_not_a_fist():
    play = Play()
    play.hold(0.5)
    play.send(hand(0.1))
    assert not play.controller.paused
