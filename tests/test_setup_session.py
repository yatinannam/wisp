import numpy as np
import pytest

from tests.hands import ASPECT, hand
from wisp.config import Settings
from wisp.setup_session import CUE_S, PINCHES, SetupSession
from wisp.tracker import TrackResult


class Person:
    """Does what the setup asks. Sizes and distances are in hand sizes."""

    def __init__(
        self, size=0.2, closed=0.1, reach=2.0, obeys=True, light=150, pinch_at=0.2, pinch_for=0.25, open_sweep=False
    ):
        self.size, self.closed, self.reach, self.obeys, self.light = size, closed, reach, obeys, light
        self.pinch_at, self.pinch_for, self.open_sweep = pinch_at, pinch_for, open_sweep

    def take_part(self, session, start=0.0):
        now, frame, x, rng = start, 0, 0.5, np.random.default_rng(1)
        asked_at, finger, cued = -10.0, "index", False
        while not session.done and now < start + 120:
            now, frame = now + 1 / 30, frame + 1
            gap, middle, x = 1.0, None, 0.5
            if session.cue_age is not None and not cued:
                asked_at, finger = now, PINCHES[session.cue_number]
            cued = session.cue_age is not None
            if self.obeys and self.pinch_at < now - asked_at < self.pinch_at + self.pinch_for:
                gap, middle = (self.closed, None) if finger == "index" else (1.0, self.closed)
            if self.obeys and session.step == "reach":
                gap = 1.0 if self.open_sweep else self.closed
                x = 0.5 + 0.5 * self.reach * self.size / ASPECT * np.sin(now * 2.5)
            jitter = rng.normal(0, 0.002, 2)
            found = hand(gap, (x + jitter[0], 0.5 + jitter[1]), size=self.size, middle=middle)
            session.add(TrackResult(frame, now, now, (found,), ASPECT), self.light)
        return session.finish()


def setup(**person):
    return Person(**person).take_part(SetupSession(Settings()))


def verdicts(report):
    return dict(report.rows)


def test_a_person_like_yatin_keeps_the_defaults():
    report = setup()
    assert report.settings.speed == pytest.approx(1.0, abs=0.06)
    assert report.settings.pinch_close == Settings().pinch_close
    assert report.settings.set_up
    assert verdicts(report)["Pinches"] == "8 of 8 noticed"


@pytest.mark.parametrize(("reach", "speed"), [(1.0, 2.0), (1.4, 1.43), (3.0, 0.67), (6.0, 0.5)])
def test_a_shorter_reach_makes_the_pointer_faster(reach, speed):
    assert setup(reach=reach).settings.speed == pytest.approx(speed, abs=0.06)


def test_loose_pinches_get_a_looser_limit():
    report = setup(closed=0.29)
    assert Settings().pinch_close < report.settings.pinch_close < report.settings.pinch_open
    assert verdicts(report)["Pinches"] == "8 of 8 noticed"
    assert report.settings.pinch_open - report.settings.pinch_close >= 0.08


def test_a_pinch_held_too_long_for_a_click_is_still_noticed():
    report = setup(pinch_for=1.1)
    assert verdicts(report)["Pinches"] == "8 of 8 noticed"
    assert "sooner" in verdicts(report)["Clicks"]
    assert report.settings.pinch_close == Settings().pinch_close
    assert "Clicks" not in verdicts(setup())


def test_a_slow_answer_to_the_cue_still_counts():
    assert verdicts(setup(pinch_at=1.6, pinch_for=0.4))["Pinches"] == "8 of 8 noticed"


def test_the_bar_is_green_for_less_time_than_a_click_may_take():
    """People hold the pinch for as long as the bar is green."""
    assert CUE_S * 1000 < Settings().tap_max_ms


def test_sweeping_an_open_hand_gives_the_same_speed():
    assert setup(reach=3.0, open_sweep=True).settings.speed == pytest.approx(0.67, abs=0.06)


def test_the_setup_waits_for_a_hand():
    session = SetupSession(Settings())
    now = 0.0
    while now < 60:
        now += 1 / 30
        session.add(TrackResult(0, now, now, (), ASPECT), 150)
    assert session.step == "spot" and "hand" in session.status.lower()
    report = session.finish()  # even if the window ends it
    assert report.settings == Settings()
    assert "no hand" in verdicts(report)["Distance"]
    Person().take_part(session, start=now)
    assert session.done and session.finish().settings.set_up


def test_the_next_finger_is_named_before_the_bar_turns_green():
    session, shown = SetupSession(Settings()), []

    class Reader(Person):
        def take_part(self, session, start=0.0):
            add = session.add

            def note(result, light):
                add(result, light)
                shown.append((session.step, session.cue_age is not None, session.cue_number, session.status))

            session.add = note
            return super().take_part(session, start)

    Reader().take_part(session)
    waiting = [(number, words) for step, green, number, words in shown if step == "pinch" and not green]
    assert any("INDEX" in words for number, words in waiting if number == 0)
    assert all("MIDDLE" in words for number, words in waiting if number == 4)


@pytest.mark.parametrize(("size", "word"), [(0.09, "closer"), (0.45, "back")])
def test_distance_advice(size, word):
    report = setup(size=size)
    assert word in verdicts(report)["Distance"]


def test_light_advice():
    assert "light" in verdicts(setup(light=40))["Light"]
    assert verdicts(setup())["Light"] == "good"


def test_doing_nothing_changes_nothing():
    report = setup(obeys=False)
    assert report.settings == Settings(set_up=True)
    assert verdicts(report)["Pinches"] == "0 of 8 noticed"


def test_the_spot_step_waits_for_a_good_spot_but_not_for_ever():
    session = SetupSession(Settings())
    Person(size=0.09).take_part(session)
    assert session.done  # it moved on, and the report says what to change


def test_it_takes_about_a_minute():
    session = SetupSession(Settings())
    start = 0.0
    Person().take_part(session, start)
    assert 35 < session.elapsed < 75


def test_what_the_window_shows():
    session = SetupSession(Settings())
    assert "spot" in session.heading.lower() or "camera" in session.heading.lower()
    assert session.progress == 0
    assert not session.highlight
