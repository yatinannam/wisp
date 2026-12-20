"""Two-finger scrolling, from the pose to the wheel."""

import pytest

from tests.hands import fist, hand, open_hand, two_fingers
from tests.test_control import Play as BasePlay
from wisp.config import Settings
from wisp.gestures import State
from wisp.scroll import Scroller


class Play(BasePlay):
    def show(self, pose, seconds, y=0.5, to=None, x=0.5, to_x=None, side="Right"):
        frames = round(seconds * 30)
        for i in range(1, frames + 1):
            part = i / frames
            at = (x + ((to_x - x) * part if to_x else 0), y + ((to - y) * part if to else 0))
            self.send(pose(at, side=side))
        return self

    @property
    def scrolled(self):
        """Wheel units so far, across and up."""
        moves = [e for e in self.mouse.events if isinstance(e, tuple) and e[0] == "scroll"]
        return sum(m[1] for m in moves), sum(m[2] for m in moves)


def ready():
    return Play().show(open_hand, 0.4)


def test_two_fingers_up_start_scrolling_without_moving_anything():
    play = ready().show(two_fingers, 0.5)
    assert play.controller.state is State.SCROLL
    assert play.mouse.events == []


@pytest.mark.parametrize(("to", "sign"), [(0.35, 1), (0.65, -1)])
def test_raising_the_hand_scrolls_up_and_lowering_it_scrolls_down(to, sign):
    play = ready().show(two_fingers, 0.3).show(two_fingers, 0.2, to=to).show(two_fingers, 0.5, y=to)
    across, up = play.scrolled
    assert sign * up > 120
    assert across == 0


def test_further_away_is_faster():
    near = ready().show(two_fingers, 0.3).show(two_fingers, 0.2, to=0.42).show(two_fingers, 1, y=0.42)
    far = ready().show(two_fingers, 0.3).show(two_fingers, 0.2, to=0.3).show(two_fingers, 1, y=0.3)
    assert far.scrolled[1] > 2 * near.scrolled[1] > 0


def test_coming_back_to_the_start_stops():
    play = ready().show(two_fingers, 0.3).show(two_fingers, 0.3, to=0.35).show(two_fingers, 0.3, y=0.35, to=0.5)
    before = play.scrolled
    play.show(two_fingers, 1)
    assert play.scrolled == before


def test_an_unsteady_hand_does_not_scroll():
    play = ready().show(two_fingers, 0.3)
    for i in range(60):
        play.send(two_fingers((0.5, 0.5 + (0.02 if i % 2 else -0.02))))
    assert play.scrolled == (0, 0)


def test_sideways_scrolls_sideways_only():
    play = ready().show(two_fingers, 0.3).show(two_fingers, 0.2, to_x=0.7).show(two_fingers, 0.5, x=0.7)
    across, up = play.scrolled
    assert across > 120 and up == 0


def test_opening_the_hand_ends_it_at_once():
    play = ready().show(two_fingers, 0.3).show(two_fingers, 0.3, to=0.35).show(open_hand, 0.2, y=0.35)
    before = play.scrolled
    assert play.controller.state is State.HOVER
    play.show(open_hand, 1, y=0.35)
    assert play.scrolled == before


def test_one_wrong_frame_does_not_interrupt():
    play = ready().show(two_fingers, 0.3).show(two_fingers, 0.3, to=0.35)
    play.send(open_hand((0.5, 0.35)))
    assert play.controller.state is State.SCROLL
    play.show(two_fingers, 0.2, y=0.35)
    assert play.controller.state is State.SCROLL


def test_losing_the_hand_stops_it():
    play = ready().show(two_fingers, 0.3).show(two_fingers, 0.3, to=0.35)
    before = play.scrolled
    for _ in range(30):
        play.send(None)
    assert play.scrolled == before


def test_a_glimpse_of_the_pose_is_not_enough():
    play = ready().show(two_fingers, 0.1).show(open_hand, 0.2, to=0.3)
    assert play.mouse.events == []


def test_the_other_hand_cannot_scroll_during_a_move():
    play = Play()
    for i in range(75):
        pinching = hand(0.1 if i > 15 else 1.0, (0.2 + i * 0.002, 0.5), size=0.2, side="Left")
        other = (0.75, 0.5 - max(0, i - 30) * 0.005)
        play.send((pinching, two_fingers(other) if i > 25 else open_hand(other)))
    assert play.controller.state is State.MOVE
    assert play.scrolled == (0, 0)


def test_it_can_be_turned_off():
    play = Play(scroll=False).show(open_hand, 0.4).show(two_fingers, 0.3).show(two_fingers, 0.5, to=0.3)
    assert play.mouse.events == []


def test_a_fist_is_not_scrolling():
    assert ready().show(fist, 0.5, to=0.3).scrolled == (0, 0)


@pytest.mark.parametrize("fps", [15, 30, 60])
def test_the_frame_rate_does_not_change_the_speed(fps):
    scroller = Scroller(Settings(scroll_speed=10, scroll_dead_zone=0.2))
    total = sum(scroller.update(i / fps, (0, 1.2))[1] for i in range(2 * fps + 1))
    assert total == pytest.approx(2 * 10 * 120, rel=0.03)


def test_a_long_gap_between_frames_does_not_jump():
    scroller = Scroller(Settings())
    scroller.update(0, (0, 1))
    assert abs(scroller.update(5, (0, 1))[1]) < 250


def test_there_is_a_top_speed():
    scroller = Scroller(Settings(scroll_max=20))
    assert sum(scroller.update(i / 30, (0, 50))[1] for i in range(31)) == pytest.approx(20 * 120, rel=0.05)
