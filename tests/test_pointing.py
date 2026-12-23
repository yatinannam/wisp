"""Pointing with the index finger: the finger moves the pointer, and a pinch is only the button."""

import numpy as np
import pytest

from tests.hands import ASPECT, features, hand, open_hand, pointing_hand
from tests.test_control import SCREENS
from wisp.config import Settings
from wisp.control import Controller, DryMouse
from wisp.gestures import State
from wisp.pointing import FingerMover, PointingPose
from wisp.tracker import TrackResult

SIZE = 0.2


class Finger:
    """A scripted pointing hand. Positions are in hand sizes, with right and down positive."""

    def __init__(self, **settings):
        self.mouse = DryMouse((960, 540))
        settings = Settings(**{"glide": False, "pointer": "finger", **settings})
        self.controller = Controller(settings, self.mouse, SCREENS)
        self.now, self.frame, self.at = 0.0, 0, np.zeros(2)

    def send(self, found):
        self.now, self.frame = self.now + 1 / 30, self.frame + 1
        self.controller.handle(TrackResult(self.frame, self.now, self.now, (found,) if found else (), ASPECT))

    def go(self, seconds, by=(0, 0), pinch=0.7, pose=pointing_hand):
        start, frames = self.at, max(1, round(seconds * 30))
        for i in range(1, frames + 1):
            self.at = start + np.array(by) * i / frames
            self.send(pose(pinch, (0.65 + self.at[0] * SIZE / ASPECT, 0.5 + self.at[1] * SIZE), size=SIZE))
        return self.mouse.position()

    @property
    def buttons(self):
        return [e for e in self.mouse.events if e != "move"]


@pytest.fixture
def finger():
    made = Finger()
    made.go(0.6)
    return made


def test_the_pointer_follows_the_finger_without_a_pinch(finger):
    x, y = finger.go(0.5, by=(0.5, 0.3))
    assert x > 1200 and y > 650
    assert finger.buttons == []


def test_the_dot_shows_when_the_finger_moves_the_pointer(finger):
    assert finger.controller.state is State.MOVE
    finger.go(0.3, pose=hand, pinch=1.0)
    assert finger.controller.state is State.HOVER


def test_an_open_hand_moves_nothing(finger):
    before = finger.mouse.position()
    finger.go(0.3, pose=hand, pinch=1.0)
    assert finger.go(0.5, by=(0.8, 0), pose=hand, pinch=1.0) == pytest.approx(before, abs=2)


def test_the_hand_can_be_moved_back_like_lifting_a_mouse(finger):
    there = finger.go(0.5, by=(0.6, 0))
    finger.go(0.3, pose=hand, pinch=1.0)
    finger.go(0.4, by=(-0.6, 0), pose=hand, pinch=1.0)
    finger.go(0.3)
    assert finger.mouse.position() == pytest.approx(there, abs=2)
    assert finger.go(0.5, by=(0.4, 0))[0] > there[0] + 150


def test_the_same_place_of_the_finger_is_the_same_place_on_the_screen(finger):
    finger.go(0.4, by=(0.6, 0))
    finger.go(2.0, by=(0.2, 0))  # slow, so it falls behind
    finger.go(0.6, by=(-0.8, 0))
    finger.go(0.4, by=(0.6, 0.3))
    finger.go(0.4, by=(-0.6, -0.3))
    assert finger.go(0.3) == pytest.approx((960, 540), abs=60)


def test_slow_movement_is_precise():
    fast, slow = Finger(), Finger()
    fast.go(0.6), slow.go(0.6)
    assert slow.go(2.0, by=(0.4, 0))[0] - 960 < 0.6 * (fast.go(0.2, by=(0.4, 0))[0] - 960)


def test_a_click_lands_where_the_pointer_was_before_the_fingers_closed(finger):
    finger.go(0.4, by=(0.5, 0))
    there = finger.go(0.4)
    for gap, shift in ((0.6, 0.03), (0.4, 0.06), (0.25, 0.09), (0.12, 0.1)):  # closing drags the hand along
        finger.go(1 / 30, by=(shift - finger.at[0] + 0.5, 0), pinch=gap)
    finger.go(0.2, pinch=0.12)
    assert finger.mouse.position() == pytest.approx(there, abs=3)
    finger.go(1 / 30, by=(-0.05, 0), pinch=0.4)
    finger.go(0.1, by=(-0.05, 0))
    assert finger.buttons == ["click"]
    assert finger.mouse.position() == pytest.approx(there, abs=3)
    finger.go(0.3)
    assert finger.go(0.4, by=(0.4, 0))[0] > there[0] + 150


def test_pinching_and_moving_drags(finger):
    before = finger.go(0.3)
    finger.go(0.2, pinch=0.1)
    after = finger.go(0.5, by=(0.6, 0), pinch=0.1)
    assert finger.controller.state is State.DRAG and finger.mouse.left_is_down
    assert after[0] > before[0] + 200
    finger.go(0.3)
    assert finger.buttons == ["left down", "left up"]
    first = finger.mouse.events.index("left down")
    assert set(finger.mouse.events[:first]) <= {"move"}


def test_moving_right_after_a_click_does_not_drag(finger):
    finger.go(0.2, pinch=0.1)
    finger.go(0.1)
    finger.go(0.5, by=(0.8, 0))
    assert finger.buttons == ["click"]


def test_the_thumb_may_rest_on_the_folded_middle_finger(finger):
    """Letting go then moves the thumb from the index finger straight to the middle one."""
    def resting(pinch, at, size):
        found = pointing_hand(pinch, at, size=size)
        if pinch < 0.3:  # the index finger bends to meet the thumb
            found.points[8] = found.points[0] + 0.95 * (found.points[6] - found.points[0])
            found.points[4] = found.points[8] + np.array([0, pinch * size, 0], np.float32)
        else:
            found.points[4] = found.points[12] + np.array([0.01, 0, 0], np.float32)
        return found

    finger.go(0.5, pose=resting)
    assert finger.buttons == []
    finger.go(0.2, pinch=0.1, pose=resting)
    finger.go(0.4, pose=resting)
    assert finger.buttons == ["click"]


def test_the_middle_finger_still_scrolls_and_right_clicks(finger):
    finger.go(0.3, pose=lambda pinch, at, size: hand(1.0, at, size))
    before = finger.mouse.position()
    finger.go(0.2, pose=lambda pinch, at, size: hand(0.6, at, size, middle=0.1))
    finger.go(0.4, pose=lambda pinch, at, size: hand(1.0, at, size))
    assert finger.buttons == ["right-click"]
    assert finger.mouse.position() == pytest.approx(before, abs=2)


def test_the_real_mouse_keeps_what_it_did(finger):
    finger.go(0.3)
    finger.mouse.move_to(300, 300)
    finger.go(0.5)
    assert finger.mouse.position() == (300, 300)
    assert finger.go(0.3, by=(0.4, 0))[0] > 330


def test_a_lost_hand_does_not_make_the_pointer_jump(finger):
    before = finger.go(0.3)
    finger.send(None), finger.send(None)
    finger.at = finger.at + (0.8, 0)
    assert finger.go(0.2) == pytest.approx(before, abs=3)


def test_waving_works_while_pointing_is_chosen():
    play = Finger()
    for x in [0.75] * 15 + [0.75 - 0.045 * i for i in range(1, 11)] + [0.3] * 5:
        play.send(open_hand((x, 0.5)))
    assert play.buttons == ["next desktop"]


def test_the_mode_can_change_at_any_moment(finger):
    finger.go(0.2, pinch=0.1)
    finger.go(0.3, by=(0.4, 0), pinch=0.1)
    assert finger.mouse.left_is_down
    finger.controller.apply(Settings(glide=False))
    assert not finger.mouse.left_is_down
    before = finger.mouse.position()
    finger.go(0.4, by=(-0.4, 0))
    assert finger.mouse.position() == before


def test_the_pose_does_not_flicker():
    pose = PointingPose()
    seen = [pose.update(i / 30, on) for i, on in enumerate([True] * 6 + [False] * 2 + [True] * 3 + [False] * 6)]
    assert seen == [False] * 3 + [True] * 11 + [False] * 3


def test_the_edge_moves_the_area_along():
    mover, now = FingerMover(Settings(), SCREENS), 0.0
    mover.begin(now, np.array([0.5, 0.5]), (960, 540))
    def go(by, seconds, start=[0.5]):
        nonlocal now
        first = start[0]
        for i in range(1, round(seconds * 30) + 1):
            now += 1 / 30
            start[0] = first + by * SIZE * i / round(seconds * 30)
            where = mover.move(now, np.array([start[0], 0.5]), SIZE)
        return where
    assert go(4, 0.8)[0] == SCREENS[0].width - 1
    assert go(-0.4, 0.4)[0] < SCREENS[0].width - 150  # and it comes back at once


@pytest.mark.parametrize("point", ["knuckle", "tip"])
def test_either_point_can_be_followed(point):
    play = Finger(finger_point=point)
    play.go(0.6)
    assert play.go(0.4, by=(0.5, 0))[0] > 1150


def test_only_the_index_finger_straight_is_pointing():
    from tests.hands import fist, posed_hand
    from wisp.features import measure

    assert measure(pointing_hand(), ASPECT).is_pointing
    assert measure(posed_hand((0, 3)), ASPECT).is_pointing  # the little finger does not matter
    for other in (open_hand(), posed_hand((0, 1)), posed_hand((1,)), fist(), hand()):
        assert not measure(other, ASPECT).is_pointing
    assert not features().is_pointing


@pytest.mark.parametrize("pinch", [0.7, 0.1])
def test_a_hand_that_leaves_the_picture_can_come_back(finger, pinch):
    """The hand that was gone must not keep control."""
    finger.go(0.5, by=(0.2, 0), pinch=pinch)
    for _ in range(30):
        finger.send(None)
    assert not finger.mouse.left_is_down and finger.controller.state is State.NO_HAND
    finger.go(0.6)
    before, events = finger.mouse.position(), len(finger.mouse.events)
    assert finger.go(0.4, by=(0.4, 0))[0] > before[0] + 100
    finger.go(0.2, pinch=0.1)
    finger.go(0.4)
    assert "click" in finger.mouse.events[events:]


def folded(reach, thumb_on_it=True):
    """Pointing, with the middle finger folded this far and the thumb resting on it."""
    def pose(pinch, at, size):
        found = pointing_hand(pinch, at, size=size)
        found.points[12] = found.points[0] + reach * (found.points[10] - found.points[0])
        if thumb_on_it:
            found.points[4] = found.points[12] + np.array([0.01, 0, 0], np.float32)
        return found
    return pose


@pytest.mark.parametrize("reach", [0.6, 0.8, 0.88, 0.95])
def test_a_thumb_on_a_loosely_folded_middle_finger_does_nothing(finger, reach):
    before = finger.mouse.position()
    finger.go(1.5, pose=folded(reach))
    assert finger.buttons == [] and finger.controller.state is State.MOVE
    assert finger.go(0.4, by=(0.4, 0), pose=folded(reach))[0] > before[0] + 100


def test_a_thumb_that_is_early_ends_up_pointing():
    """The thumb meets the middle finger while the hand still closes to a pointing one."""
    play = Finger()
    play.go(0.5, pose=lambda pinch, at, size: hand(1.0, at, size))
    play.go(0.1, pose=lambda pinch, at, size: hand(0.8, at, size, middle=0.1))
    play.go(1.2, pose=folded(0.8))
    before = play.mouse.position()
    play.go(0.5, by=(0.4, 0), pose=folded(0.8))
    assert play.buttons == [] and play.mouse.position()[0] > before[0] + 100


def test_a_moving_mouse_is_never_pulled_back(finger):
    finger.go(0.3)
    for i in range(30):
        finger.mouse.move_to(960 + 10 * i, 540)
        finger.go(1 / 30)
        assert finger.mouse.position() == (960 + 10 * i, 540)


@pytest.mark.parametrize("nudge", [0.05, 0.1])
def test_the_pointer_stays_where_something_was_dropped(finger, nudge):
    finger.go(0.2, pinch=0.1)
    finger.go(0.5, by=(0.6, 0), pinch=0.1)
    finger.go(0.4, pinch=0.1)
    for gap in (0.19, 0.2, 0.205, 0.21, 0.45, 0.6, 0.7):  # opening slowly pushes the hand
        finger.go(1 / 30, by=(nudge / 7, 0), pinch=gap)
    while finger.mouse.left_is_down:
        finger.go(1 / 30)
    dropped = finger.mouse.position()
    assert finger.go(0.6) == pytest.approx(dropped, abs=3)


def test_a_pinch_in_a_fast_movement_does_not_throw_the_pointer_far_back(finger):
    finger.go(0.3, by=(1.2, 0))
    before = finger.mouse.position()
    finger.go(0.1, pinch=0.1)
    assert abs(finger.mouse.position()[0] - before[0]) < 0.12 * SCREENS[0].height


def test_changing_the_point_to_follow_does_not_jump(finger):
    before = finger.go(0.3)
    finger.controller.apply(Settings(glide=False, pointer="finger", finger_point="tip"))
    assert finger.go(0.3) == pytest.approx(before, abs=3)
