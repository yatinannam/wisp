import numpy as np
import pytest

from tests.test_hand_model import hand3d, turned
from wisp import teach
from wisp.teach import LESSONS, MOST_SESSIONS, TeachSession, load_samples
from wisp.tracker import Hand

ASPECT = 4 / 3


def seen(finger, rng, flat=False):
    """What the tracker would report for a 3D hand."""
    world = turned(hand3d(8 if finger == "index" else 12, rng), rng.uniform(-80, 80), rng.uniform(-20, 20))
    world = world + rng.normal(0, 0.02, world.shape)
    image = world * [0.2 / ASPECT, -0.2, 0.2] + [0.5, 0.8, 0]
    return Hand(image.astype(np.float32), "Right", 0.9, None if flat else (world * 0.09).astype(np.float32))


def take_part(session, answer=lambda lesson: lesson.finger, seconds=200, seed=0):
    rng, now = np.random.default_rng(seed), 0.0
    while not session.done and now < seconds:
        now += 1 / 30
        session.add(now, seen(answer(session.lesson), rng), ASPECT)
    return now


@pytest.fixture
def session():
    return TeachSession(frames_each=60, pause_s=0.5)


def test_every_finger_is_taught_and_then_tested():
    for testing in (False, True):
        assert {x.finger for x in LESSONS if x.is_test is testing} == {"index", "middle"}


def test_a_full_session_gives_a_working_model(session):
    took = take_part(session)
    assert session.done
    assert took < 30
    report = session.finish()
    assert report.model is not None
    assert report.model_right > 0.95
    rng = np.random.default_rng(9)
    assert report.model.which(np.array([seen("index", rng).world for _ in range(50)])).mean() > 0.7
    assert report.model.which(np.array([seen("middle", rng).world for _ in range(50)])).mean() < -0.7


def test_the_countdown_starts_at_the_right_number():
    session = TeachSession(pause_s=3.0)
    session.add(0.0, None, ASPECT)
    assert session.status.endswith("Starting in 3")


def test_the_lesson_window_says_how_to_stop():
    assert "Esc" in teach.TITLE and "debug" not in teach.TITLE


def test_nothing_is_recorded_during_the_pause_before_each_lesson(session):
    rng = np.random.default_rng(1)
    for i in range(14):  # 0.47 seconds
        session.add(i / 30, seen("index", rng), ASPECT)
    assert session.progress == 0
    assert session.is_waiting


def test_lessons_wait_for_the_hand(session):
    for i in range(300):
        session.add(i / 30, None, ASPECT)
    assert session.lesson is LESSONS[0]
    assert session.progress == 0


def test_an_open_hand_does_not_count(session):
    hand = seen("index", np.random.default_rng(2))
    hand.points[4] = hand.points[0]
    for i in range(300):
        session.add(i / 30, hand, ASPECT)
    assert session.progress == 0


def test_pinching_the_wrong_finger_is_noticed_and_nothing_is_learned(session):
    """Right during teaching, swapped during the test."""
    take_part(session, lambda x: x.finger if not x.is_test else {"index": "middle", "middle": "index"}[x.finger])
    report = session.finish()
    assert report.model is None
    assert "again" in report.message


def test_a_model_that_is_no_better_than_distance_is_not_used(session, monkeypatch):
    take_part(session)

    class Guessing:
        def which(self, points):
            return np.where(np.arange(len(points)) % 2, 1.0, -1.0)

    monkeypatch.setattr("wisp.teach.train", lambda *a, **k: Guessing())
    report = session.finish()
    assert report.model is None
    assert report.distance_right > 0.9
    assert "again" not in report.message  # the person did nothing wrong
    assert "distance" in report.message


def test_hands_without_3d_points_are_skipped(session):
    rng = np.random.default_rng(3)
    for i in range(200):
        session.add(i / 30, seen("index", rng, flat=True), ASPECT)
    assert session.progress == 0


def test_the_samples_can_be_saved_for_later(session, tmp_path):
    take_part(session)
    session.save_samples(tmp_path / "samples.npz")
    with np.load(tmp_path / "samples.npz") as d:
        assert d["world"].shape[1:] == (21, 3)
        assert len(d["world"]) == len(d["image"]) == len(d["lesson"]) == 60 * len(LESSONS)
        assert set(d.files) == {"session", "lesson", "finger", "world", "image"}
        for name in d.files:  # 21 points with 3 numbers each, so no room for a picture
            assert d[name].shape[1:] in ((), (21, 3)), name


def test_a_new_session_builds_on_earlier_ones(session, tmp_path, monkeypatch):
    path, sizes = tmp_path / "samples.npz", []
    real = teach.train
    monkeypatch.setattr("wisp.teach.train", lambda points, answers: sizes.append(len(points)) or real(points, answers))
    take_part(session)
    session.finish()
    session.save_samples(path)
    second = TeachSession(frames_each=60, pause_s=0.5, earlier=load_samples(path))
    take_part(second, seed=5)
    assert second.finish().model is not None
    second.save_samples(path)
    each = 60 * len(LESSONS)
    assert sizes[1] == each
    assert sizes[3] == 2 * each
    assert len(load_samples(path)["world"]) == 2 * each


def test_only_the_latest_sessions_are_kept(session, tmp_path):
    path = tmp_path / "samples.npz"
    for seed in range(MOST_SESSIONS + 2):
        session = TeachSession(frames_each=10, pause_s=0.1, earlier=load_samples(path))
        take_part(session, seed=seed)
        session.save_samples(path)
    assert len(set(load_samples(path)["session"].tolist())) == MOST_SESSIONS


def test_samples_from_the_first_version_are_still_used(session, tmp_path):
    """The first version did not number its sessions."""
    path = tmp_path / "samples.npz"
    take_part(session)
    session.save_samples(path)
    with np.load(path) as d:
        np.savez(path, **{k: d[k] for k in ("lesson", "finger", "world", "image")})
    assert set(load_samples(path)["session"].tolist()) == {0}


def test_missing_or_broken_samples_start_from_nothing(tmp_path):
    assert load_samples(tmp_path / "none.npz") is None
    (tmp_path / "broken.npz").write_bytes(b"broken")
    assert load_samples(tmp_path / "broken.npz") is None
