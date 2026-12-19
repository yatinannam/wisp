import threading
import time

import numpy as np
import pytest

from tests.hands import ASPECT, hand
from wisp.config import Settings
from wisp.control import Controller, DryMouse, Glider, adjust
from wisp.cursor import Screen
from wisp.gestures import State
from wisp.tracker import TrackResult

SCREENS = [Screen(0, 0, 1920, 1080)]


class Play:
    """Feeds a controller a scripted hand, without waiting for real time to pass."""

    def __init__(self, **settings):
        self.mouse = DryMouse((960, 540))
        self.controller = Controller(Settings(glide=False, **settings), self.mouse, SCREENS)
        self.now, self.frame = 0.0, 0

    def hold(self, seconds, pinch=1.0, x=0.5, to=None, **pose):
        frames = round(seconds * 30)
        for i in range(1, frames + 1):
            self.send(hand(pinch, (x + ((to - x) * i / frames if to else 0), 0.5), **pose))
        return self.mouse.position()

    def send(self, found):
        self.now, self.frame = self.now + 1 / 30, self.frame + 1
        self.controller.handle(TrackResult(self.frame, self.now, self.now, found, ASPECT))


def test_nothing_moves_without_a_pinch():
    play = Play()
    assert play.hold(1, x=0.3, to=0.7) == (960, 540)


def test_a_pinch_moves_the_pointer_and_letting_go_stops_it():
    play = Play()
    play.hold(0.5)
    moved = play.hold(0.5, pinch=0.1, x=0.5, to=0.6)
    assert moved[0] > 1000
    assert play.hold(0.5, x=0.6, to=0.3) == pytest.approx(moved, abs=45)


def test_the_hand_can_be_repositioned_to_keep_going():
    play = Play()
    play.hold(0.5)
    first = play.hold(0.6, pinch=0.1, x=0.5, to=0.6)
    play.hold(0.4, x=0.6, to=0.5)
    second = play.hold(0.6, pinch=0.1, x=0.5, to=0.6)
    assert second[0] > first[0] + 40


def test_the_next_pinch_starts_from_where_the_real_mouse_left_the_pointer():
    play = Play()
    play.hold(0.5)
    play.hold(0.5, pinch=0.1, x=0.5, to=0.6)
    play.hold(0.2)
    play.mouse.move_to(200, 200)
    assert play.hold(0.4, pinch=0.1) == pytest.approx((200, 200), abs=3)


def test_a_hand_that_jumps_during_a_gap_does_not_drag_the_pointer():
    play = Play()
    play.hold(0.5)
    before = play.hold(0.5, pinch=0.1)
    play.send(None), play.send(None)
    assert play.hold(0.3, pinch=0.1, x=0.8) == pytest.approx(before, abs=3)
    assert play.controller.state is State.MOVE


def test_the_ignored_hand_is_named():
    play = Play()
    play.hold(0.3, side="Left")
    assert "left" in play.controller.notice
    play.hold(0.6)
    assert play.controller.notice is None


def test_an_error_stops_control_and_is_reported():
    play = Play()
    play.hold(0.5)

    def explode(*_):
        raise OSError("blocked")

    play.mouse.move_to = explode
    play.hold(0.5, pinch=0.1, x=0.5, to=0.6)
    assert "blocked" in play.controller.notice
    play.hold(0.5)


def test_settings_can_change_while_running():
    slow, fast = Play(), Play()
    fast.controller.apply(Settings(glide=False, speed=2.0))
    ends = []
    for play in (slow, fast):
        play.hold(0.5)
        ends.append(play.hold(0.6, pinch=0.1, x=0.5, to=0.55)[0] - 960)
    assert ends[1] == pytest.approx(2 * ends[0], rel=0.1)


def test_glide_takes_small_steps_and_ends_on_the_target():
    mouse, seen = DryMouse((0, 0)), []
    real_move = mouse.move_to
    mouse.move_to = lambda x, y: (seen.append((x, y)), real_move(x, y))
    glider = Glider(mouse, duration_ms=24)
    glider.go((90, 30))
    time.sleep(0.15)
    glider.stop()
    assert seen == [(30, 10), (60, 20), (90, 30)]


def test_glide_can_be_finished_early():
    mouse = DryMouse((0, 0))
    glider = Glider(mouse, duration_ms=1000)
    glider.go((90, 30))
    glider.finish()
    assert mouse.position() == (90, 30)
    glider.stop()
    glider.stop()
    assert not any(t.name == "wisp-glide" for t in threading.enumerate())


def test_live_keys_change_one_setting_each():
    s = Settings()
    assert adjust(s, "+").speed > s.speed > adjust(s, "-").speed
    assert adjust(s, "]").min_cutoff < s.min_cutoff < adjust(s, "[").min_cutoff
    assert adjust(s, "g").glide is not s.glide
    assert adjust(adjust(s, "k"), "k") == s
    assert adjust(s, "x") is s
    assert adjust(s, "") is s
    for _ in range(200):
        s = adjust(adjust(s, "-"), "]")
    assert s.speed > 0.1 and s.min_cutoff > 0.05
    assert np.isfinite(s.speed)
