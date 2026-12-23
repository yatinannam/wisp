import json

import numpy as np
import pytest

from tests.hands import ASPECT, open_hand
from wisp.config import Settings
from wisp.recorder import load
from wisp.teach_waves import WAVES, WaveSession
from wisp.tracker import TrackResult


def take_part(session, distance=2.0, seconds=0.3, obey=True, sloppy=0.0, lean=0):
    """Wave when asked. `distance` is in hand sizes. With `lean`, flick the wrist that far instead."""
    rng, now, frame, cue_seen, began = np.random.default_rng(0), 0.0, 0, None, 0.0
    while not session.done and now < 200:
        now, frame = now + 1 / 30, frame + 1
        if session.cue is not None and session.cue != cue_seen:
            cue_seen, began = session.cue, now
            distance_now = distance * (1 - sloppy * rng.random())
        sign = 1 if session.lesson.direction == "right" else -1
        start = 0.5 - sign * 0.2
        part = 0.0
        if cue_seen is not None and obey:
            since = now - began
            part = min(since / seconds, 1) if since < 1.2 else max(0.0, 1 - (since - 1.2) / 0.9)
            part *= distance_now
        x = start + sign * part * 0.2 / ASPECT
        hand = open_hand((0.5 if lean else x, 0.5), side=session.lesson.hand.title(), lean=sign * lean * part / distance)
        session.add(TrackResult(frame, now, now, (hand,), ASPECT))
    return now


def test_every_hand_waves_every_way():
    assert {(w.hand, w.direction) for w in WAVES} == {(h, d) for h in ("right", "left") for d in ("left", "right")}


@pytest.mark.parametrize("side", ["left", "right"])
def test_only_the_chosen_hand_has_to_wave(side):
    """Wisp ignores the other one, so its waves could never be found."""
    session = WaveSession(Settings(hand=side))
    assert take_part(session) < 45
    report = session.finish()
    assert [found for _, found, _ in report.rows] == [5, 5]
    assert all(row[0].startswith(side.title()) for row in report.rows)


def test_clear_waves_are_all_found():
    session = WaveSession(Settings())
    assert take_part(session) < 90
    report = session.finish()
    assert [found for _, found, _ in report.rows] == [5, 5, 5, 5]
    assert report.wrong == 0
    assert report.settings.wave_distance >= 1.2


def test_wrist_flicks_are_all_found():
    session = WaveSession(Settings())
    take_part(session, lean=40)
    report = session.finish()
    assert [found for _, found, _ in report.rows] == [5, 5, 5, 5]
    assert report.wrong == 0


def test_gentle_waves_lower_the_limit():
    session = WaveSession(Settings())
    take_part(session, distance=1.25, sloppy=0.08)
    report = session.finish()
    assert sum(found for _, found, _ in report.rows) >= 18
    assert 1.0 <= report.settings.wave_distance < 1.25


def test_the_limit_never_gets_so_low_that_normal_use_would_wave():
    session = WaveSession(Settings())
    take_part(session, distance=0.8)
    assert session.finish().settings.wave_distance >= 1.05


def test_doing_nothing_changes_nothing():
    session = WaveSession(Settings())
    take_part(session, obey=False)
    report = session.finish()
    assert sum(found for _, found, _ in report.rows) == 0
    assert report.settings == Settings()


def test_the_screen_says_when_and_where_to_wave():
    session = WaveSession(Settings(), reps=1, ready_s=0.5)
    assert "RIGHT" in session.heading and "LEFT" in session.heading
    assert not session.highlight
    now = 0.0
    while session.cue is None:
        now += 1 / 30
        session.add(TrackResult(1, now, now, (), ASPECT))
    assert session.highlight
    assert "NOW" in session.status


def test_the_recording_can_be_replayed(tmp_path):
    session = WaveSession(Settings(), reps=1, ready_s=0.5)
    take_part(session)
    session.save(tmp_path / "waves.json")
    assert len(load(tmp_path / "waves.json")) > 100
    cues = json.loads((tmp_path / "waves.json").read_text("utf-8"))["cues"]
    assert [(c["hand"], c["direction"]) for c in cues] == [(w.hand, w.direction) for w in WAVES]


@pytest.mark.parametrize("settings", [Settings(waves=False), Settings(wave_left="previous")])
def test_it_works_whatever_the_wave_settings_are(settings):
    session = WaveSession(settings)
    take_part(session)
    report = session.finish()
    assert sum(found for _, found, _ in report.rows) == 20
    assert report.settings.wave_left == settings.wave_left
