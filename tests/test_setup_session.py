import numpy as np
import pytest

from tests.hands import ASPECT, hand
from wisp.config import Settings
from wisp.setup_session import PINCHES, SetupSession
from wisp.tracker import TrackResult


class Person:
    """Does what the setup asks. Sizes and distances are in hand sizes."""

    def __init__(self, size=0.2, closed=0.1, reach=2.0, obeys=True, light=150):
        self.size, self.closed, self.reach, self.obeys, self.light = size, closed, reach, obeys, light

    def take_part(self, session, start=0.0):
        now, frame, x, rng = start, 0, 0.5, np.random.default_rng(1)
        while not session.done and now < start + 120:
            now, frame = now + 1 / 30, frame + 1
            gap, middle, x = 1.0, None, 0.5
            if self.obeys and session.step == "pinch" and session.cue_age is not None and 0.2 < session.cue_age < 0.45:
                finger = PINCHES[session.cue_number]
                gap, middle = (self.closed, None) if finger == "index" else (1.0, self.closed)
            if self.obeys and session.step == "reach":
                gap = self.closed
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
