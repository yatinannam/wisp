import threading
import time
from dataclasses import replace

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
        hands = found if isinstance(found, tuple) else (found,) if found else ()
        self.controller.handle(TrackResult(self.frame, self.now, self.now, hands, ASPECT))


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


def two(left=1.0, right=1.0, left_x=0.25, right_x=0.75):
    return hand(left, (left_x, 0.5), side="Left"), hand(right, (right_x, 0.5), side="Right")


def test_whichever_hand_pinches_moves_the_pointer():
    for side in ("left", "right"):
        play = Play()
        for _ in range(15):
            play.send(two())
        for i in range(20):
            play.send(two(**{side: 0.1, f"{side}_x": (0.25 if side == "left" else 0.75) + 0.005 * i}))
        assert play.mouse.position()[0] > 1000, side


def test_the_other_hand_cannot_take_over_in_the_middle_of_a_move():
    play = Play()
    for _ in range(15):
        play.send(two())
    for _ in range(15):
        play.send(two(right=0.1))
    before = play.mouse.position()
    for i in range(20):
        play.send(two(right=0.1, left=0.1, left_x=0.25 + 0.01 * i))
    assert play.mouse.position() == pytest.approx(before, abs=3)
    for _ in range(10):
        play.send(two())
    for i in range(20):
        play.send(two(left=0.1, left_x=0.25 + 0.005 * i))
    assert play.mouse.position()[0] > before[0] + 30


def test_hands_listed_in_a_different_order_are_not_mixed_up():
    play = Play()
    for _ in range(15):
        play.send(two())
    for i in range(20):
        pair = two(right=0.1)
        play.send(pair if i % 2 else pair[::-1])
    assert play.mouse.position() == pytest.approx((960, 540), abs=3)
    assert play.controller.state is State.PRESSED


def test_one_hand_found_twice_counts_once():
    play = Play()
    for _ in range(15):
        play.send((hand(1.0, (0.5, 0.5)), hand(1.0, (0.51, 0.5), side="Left")))
    for i in range(20):
        x = 0.5 + 0.005 * i
        play.send((hand(0.1, (x, 0.5)), hand(0.1, (x + 0.01, 0.5), side="Left")))
    assert play.mouse.position()[0] > 1000


@pytest.mark.parametrize("which", ["either", "right"])
def test_a_small_ghost_on_the_hand_does_not_click(which):
    """The tracker sometimes sees a second, half-size open hand on a pinched one, and is surer of it."""
    play = Play(hand=which)
    play.hold(0.6, size=0.24)
    pinched = hand(0.1, (0.5, 0.5), size=0.24)
    ghost = replace(hand(1.0, (0.5, 0.45), size=0.13, side="Left"), score=0.99)
    for i in range(40):  # longer than a click may take
        play.send((ghost, pinched) if i % 5 in (1, 2) else pinched)
    play.hold(0.5, size=0.24)
    assert "click" not in play.mouse.events


def test_moving_the_hand_right_moves_the_pointer_right():
    play = Play()
    play.hold(0.5)
    assert play.hold(0.5, pinch=0.1, x=0.5, to=0.6)[0] > 1000
    play.hold(0.3, x=0.6)
    assert play.hold(0.5, pinch=0.1, x=0.6, to=0.4)[0] < 900


def test_the_ignored_hand_is_named():
    play = Play(hand="right")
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
    for _ in range(8):
        play.hold(0.4, pinch=0.1, x=0.5, to=0.6)
        play.hold(0.3)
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
    assert adjust(s, "k").anchor == "palm"
    assert adjust(adjust(s, "k"), "k") == s
    assert adjust(s, "x") is s
    assert adjust(s, "") is s
    assert adjust(adjust(s, "+"), "r") == s
    assert adjust(Settings(hand="left", speed=3), "r") == Settings(hand="left")
    assert adjust(s, ".").tap_max_ms > s.tap_max_ms > adjust(s, ",").tap_max_ms
    for _ in range(200):
        s = adjust(adjust(adjust(s, "-"), "]"), ".")
    assert s.tap_max_ms <= 1500
    assert s.speed > 0.1 and s.min_cutoff > 0.05
    assert np.isfinite(s.speed)


def test_a_screen_connected_later_can_be_used():
    screens = [Screen(0, 0, 1920, 1080)]
    play = Play()
    play.controller = Controller(Settings(glide=False), play.mouse, lambda: list(screens))
    play.hold(0.5)
    play.hold(0.3, pinch=0.1)
    play.hold(0.3)
    screens.append(Screen(1920, 0, 2560, 1440))
    play.mouse.move_to(2600, 500)
    assert play.hold(0.4, pinch=0.1, to=0.6)[0] > 2700
    play.hold(0.3, x=0.6)
    play.mouse.move_to(2600, 500)
    screens.clear()  # as Windows says for a moment while screens change
    assert play.hold(0.4, pinch=0.1, x=0.5, to=0.6)[0] > 2700
    assert play.controller.notice is None


def test_one_error_is_forgiven_but_not_a_series():
    play = Play()
    play.hold(0.5)
    working, failures = play.controller._handle, [1]

    def fragile(*args):
        if failures[0]:
            failures[0] -= 1
            raise OSError("blocked")
        return working(*args)

    play.controller._handle = fragile
    play.hold(0.5)
    assert play.controller.notice is None
    assert play.hold(0.5, pinch=0.1, to=0.6)[0] > 1000
    failures[0] = 100
    play.hold(0.5)
    assert "blocked" in play.controller.notice


def test_gliding_survives_an_error():
    class Fragile(DryMouse):
        failures = 1

        def move_to(self, x, y):
            if self.failures:
                self.failures -= 1
                raise OSError("blocked")
            super().move_to(x, y)

    mouse = Fragile()
    glider = Glider(mouse, 9)
    glider.go((30, 0))
    time.sleep(0.05)
    glider.go((60, 0))
    end = time.monotonic() + 2
    while mouse.position() != (60, 0) and time.monotonic() < end:
        time.sleep(0.005)
    assert mouse.position() == (60, 0)
    glider.stop()
