from dataclasses import replace

import numpy as np
import pytest

from tests.hands import ASPECT, hand
from wisp.recorder import Recorder, load, recording_path
from wisp.tracker import TrackResult


def test_a_recording_can_be_read_back(tmp_path):
    recorder = Recorder()
    recorder.add(TrackResult(1, 10.0, 10.02, (hand(0.3), hand(0.9, side="Left")), ASPECT))
    recorder.add(TrackResult(2, 10.0333, 10.05, (), ASPECT))
    path = tmp_path / "new" / "taps.json"
    recorder.save(path)
    first, second = load(path)
    assert [h.handedness for h in first.hands] == ["Right", "Left"]
    assert np.allclose(first.hands[0].points, hand(0.3).points, atol=1e-4)
    assert first.aspect == pytest.approx(ASPECT, abs=1e-3)
    assert second.hands == ()
    assert second.captured_at - first.captured_at == pytest.approx(0.0333, abs=1e-4)


def test_3d_points_are_kept_when_there_are_any(tmp_path):
    flat, full = hand(), replace(hand(), world=np.full((21, 3), 0.04, np.float32))
    recorder = Recorder()
    recorder.add(TrackResult(1, 0.0, 0.0, (flat, full), ASPECT))
    recorder.save(tmp_path / "a.json")
    hands = load(tmp_path / "a.json")[0].hands
    assert hands[0].world is None
    assert np.allclose(hands[1].world, 0.04)


def test_recordings_start_at_zero_and_hold_only_numbers(tmp_path):
    recorder = Recorder()
    recorder.add(TrackResult(1, 98765.4, 98765.5, (hand(),), ASPECT))
    recorder.save(tmp_path / "a.json")
    text = (tmp_path / "a.json").read_text("utf-8")
    assert "98765" not in text
    assert load(tmp_path / "a.json")[0].captured_at == 0


@pytest.mark.parametrize("name", ["../evil", "a/b", "c:\\x", "", "con fig?"])
def test_recording_names_cannot_leave_the_folder(name):
    with pytest.raises(ValueError):
        recording_path(name)


def test_recording_names_become_json_files():
    assert recording_path("my-taps_2").name == "my-taps_2.json"
