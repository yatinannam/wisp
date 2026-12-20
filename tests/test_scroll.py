"""Grabbing the page with thumb and middle finger, from the pinch to the wheel."""

import time

import pytest

from tests.hands import ASPECT, hand, open_hand
from tests.test_control import SCREENS
from wisp.config import Settings
from wisp.control import Controller, DryMouse
from wisp.gestures import State
from wisp.scroll import Scroller
from wisp.tracker import TrackResult


class SteppedScroller(Scroller):
    """Time passes only when the test says so."""

    def _wake(self):
        pass


class Play:
    """A scripted hand. Positions are in hand sizes, with up and right positive."""

    SIZE = 0.2

    def __init__(self, fps=30, **settings):
        self.mouse = DryMouse((960, 540))
        settings = Settings(glide=False, **settings)
        self.scroller = SteppedScroller(self.mouse, settings)
        self.controller = Controller(settings, self.mouse, SCREENS, scroller=self.scroller)
        self.now, self.frame, self.fps, self.at = 0.0, 0, fps, (0.0, 0.0)

    def send(self, found):
        self.now, self.frame = self.now + 1 / self.fps, self.frame + 1
        hands = found if isinstance(found, tuple) else (found,) if found else ()
        self.controller.handle(TrackResult(self.frame, self.now, self.now, hands, ASPECT))
        for _ in range(4):
            self.scroller.advance(1 / self.fps / 4)

    def hold(self, seconds, up=0.0, right=0.0, **fingers):
        """Keep the fingers like this while the hand travels this far."""
        frames, (x, y) = max(1, round(seconds * self.fps)), self.at
        for i in range(1, frames + 1):
            self.at = (x + right * i / frames, y + up * i / frames)
            place = (0.5 + self.at[0] * self.SIZE / ASPECT, 0.5 - self.at[1] * self.SIZE)
            self.send(hand(at=place, size=self.SIZE, **fingers))
        return self

    def grab(self, seconds, **movement):
        return self.hold(seconds, middle=0.1, **movement)

    @property
    def scrolled(self):
        """Wheel units so far, across and up."""
        moves = [e for e in self.mouse.events if isinstance(e, tuple)]
        return sum(m[1] for m in moves), sum(m[2] for m in moves)

    @property
    def buttons(self):
        return [e for e in self.mouse.events if isinstance(e, str) and e != "move"]


def ready(**settings):
    return Play(**settings).hold(0.5)


def test_the_page_follows_the_hand():
    up = ready().grab(0.5, up=1).grab(0.3)
    down = ready().grab(0.5, up=-1).grab(0.3)
    assert up.controller.state is State.SCROLL
    assert up.scrolled[1] < -240  # the page goes up with the hand, so it shows what is further down
    assert down.scrolled[1] > 240
    assert up.scrolled[0] == down.scrolled[0] == 0
    assert up.buttons == down.buttons == []
    assert up.mouse.position() == (960, 540)


def test_the_direction_can_be_turned_around():
    assert ready(scroll_natural=False).grab(0.5, up=1).grab(0.3).scrolled[1] > 240


def test_a_still_hand_holds_the_page_still():
    play = ready().grab(0.4, up=1).grab(0.4)
    before = play.scrolled
    for i in range(60):
        play.grab(1 / 30, up=0.01 if i % 2 else -0.01)
    assert abs(play.scrolled[1] - before[1]) <= 24


def test_slow_movement_is_precise_and_quick_movement_goes_far():
    slow = ready().grab(0.2, up=0.12).grab(4, up=1).grab(0.5).scrolled[1]
    quick = ready().grab(0.2, up=0.12).grab(0.25, up=1).grab(0.5).scrolled[1]
    assert 360 < -slow < 720  # 3 to 6 notches for a whole hand size
    assert quick < 1.8 * slow


def test_letting_go_while_moving_throws_the_page():
    play = ready().grab(0.3, up=1.2)
    held = play.scrolled[1]
    play.hold(0.1, up=0.3).hold(2)
    assert play.scrolled[1] < held - 360
    end = play.scrolled
    play.hold(1)
    assert play.scrolled == end  # and it comes to rest


def test_a_page_is_never_thrown_against_the_stroke():
    """Recorded: the hand was already on its way back when the fingers opened."""
    play = ready().grab(0.5, up=1.5).grab(0.2, up=-0.5)
    play.hold(0.2, up=-0.3)
    released = play.scrolled[1]
    assert not play.scroller.is_gliding
    play.hold(1)
    assert abs(play.scrolled[1] - released) < 60


def test_a_glide_slows_down_evenly():
    play = ready().grab(0.3, up=1.2).hold(0.1, up=0.3)
    parts, last = [], play.scrolled[1]
    for _ in range(6):
        play.hold(0.15)
        parts.append(last - play.scrolled[1])
        last = play.scrolled[1]
    assert parts == sorted(parts, reverse=True)


def test_stopping_before_letting_go_does_not_throw():
    play = ready().grab(0.4, up=1).grab(0.4)
    before = play.scrolled[1]
    play.hold(1)
    assert abs(play.scrolled[1] - before) <= 12


def test_bringing_the_open_hand_back_does_nothing():
    play = ready().grab(0.4, up=1).grab(0.4).hold(0.3)
    before = play.scrolled
    play.hold(0.3, up=-1).hold(0.5)
    assert play.scrolled == before


def test_strokes_add_up():
    play = ready()
    for _ in range(3):
        play.grab(0.35, up=1).grab(0.2).hold(0.3, up=-1).hold(0.1)
    one = ready().grab(0.35, up=1).grab(0.2).hold(0.4).scrolled[1]
    assert play.scrolled[1] == pytest.approx(3 * one, rel=0.15)
    assert play.buttons == []


@pytest.mark.parametrize("finger", [{"pinch": 0.1}, {"middle": 0.1}])
def test_pinching_catches_a_gliding_page(finger):
    play = ready().grab(0.3, up=1.5).hold(0.2)
    assert play.scroller.is_gliding
    play.hold(0.12, **finger)
    before = play.scrolled
    play.hold(1)
    assert play.scrolled == before
    assert "right-click" not in play.buttons


def test_a_right_click_still_works_after_the_page_has_stopped():
    play = ready().grab(0.4, up=1).grab(0.4).hold(1)
    play.grab(0.15).hold(0.5)
    assert play.buttons == ["right-click"]


def test_sideways_movement_scrolls_sideways_only():
    play = ready().grab(0.5, right=1, up=0.2).grab(0.3)
    across, up = play.scrolled
    assert across < -240 and up == 0


def test_a_slanted_stroke_still_goes_straight_up():
    across, up = ready().grab(0.5, right=0.6, up=1).grab(0.3).scrolled
    assert across == 0 and up < -240


def test_holding_first_drags_instead():
    play = ready().grab(0.6).grab(0.4, right=1)
    assert play.controller.state is State.DRAG
    assert play.buttons == ["left down"]
    assert play.scrolled == (0, 0)
    assert play.mouse.position()[0] > 1000
    play.hold(0.5)
    assert play.buttons == ["left down", "left up"]


def test_it_says_when_moving_will_drag():
    play = ready().grab(0.3)
    assert play.controller.notice is None
    assert play.grab(0.25).controller.notice == "Move to drag"


def test_losing_the_hand_in_a_quick_stroke_lets_the_page_glide_to_a_stop():
    play = ready().grab(0.3, up=1.5)
    before = play.scrolled[1]
    for _ in range(90):
        play.send(None)
    end = play.scrolled[1]
    assert before - 3600 < end < before
    play.send(None)
    assert play.scrolled[1] == end


def test_a_short_gap_does_not_jump():
    play = ready().grab(0.4, up=0.5).grab(0.3)
    before = play.scrolled[1]
    play.send(None)
    play.send(None)
    play.at = (0.0, play.at[1] + 1.0)
    play.grab(0.3)
    assert abs(play.scrolled[1] - before) < 60
    assert play.controller.state is State.SCROLL


def test_the_other_hand_cannot_scroll_during_a_move():
    play = Play()
    for i in range(75):
        moving = hand(0.1 if i > 15 else 1.0, (0.2 + i * 0.002, 0.5), size=0.2, side="Left")
        other = (0.75, 0.5 - max(0, i - 30) * 0.005)
        play.send((moving, hand(at=other, size=0.2, middle=0.1) if i > 25 else open_hand(other)))
    assert play.controller.state is State.MOVE
    assert play.scrolled == (0, 0)


def test_two_fingers_up_do_nothing():
    """This was the first way to scroll. It started by accident and broke off in every stroke."""
    from tests.hands import posed_hand

    play = ready()
    for i in range(40):
        play.send(posed_hand((0, 1), (0.5, 0.5 - i * 0.005)))
    assert play.mouse.events == []


def test_the_frame_rate_changes_little():
    amounts = [ready(fps=fps).grab(0.5, up=1).grab(0.4).scrolled[1] for fps in (15, 30, 60)]
    assert max(amounts) < 0.75 * min(amounts) < 0


# The part that sends wheel steps


def test_movement_is_spread_into_small_even_steps():
    mouse = DryMouse()
    scroller = SteppedScroller(mouse, Settings())
    for _ in range(30):  # one second at 30 results
        scroller.push((0, 40))
        for _ in range(4):
            scroller.advance(1 / 120)
    steps = [e[2] for e in mouse.events][12:]
    assert max(steps) <= 20
    assert len(steps) > 90


def test_it_sends_steps_on_its_own_and_then_rests():
    mouse = DryMouse()
    scroller = Scroller(mouse, Settings(scroll_glide_ms=50))
    scroller.push((0, 240))
    scroller.throw((0, 2000))
    time.sleep(0.6)
    sent = len(mouse.events)
    assert sent > 10
    assert sum(e[2] for e in mouse.events) > 240
    time.sleep(0.1)
    assert len(mouse.events) == sent
    scroller.stop()


def test_nothing_is_sent_after_stopping():
    mouse = DryMouse()
    scroller = Scroller(mouse, Settings())
    scroller.throw((0, 5000))
    time.sleep(0.05)
    scroller.stop()
    sent = len(mouse.events)
    time.sleep(0.1)
    assert len(mouse.events) == sent
