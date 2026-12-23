import numpy as np
import pytest

from wisp.hand_model import VERSION, HandModel, load_model, shape_of, train

KNUCKLES = {5: (0.26, 1.02, 0.05), 9: (0, 1, 0), 13: (-0.27, 0.89, 0), 17: (-0.44, 0.73, 0.05)}


def turned(points, degrees, lean=0.0):
    a, b = np.radians(degrees), np.radians(lean)
    around = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    forward = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    return points @ (forward @ around).T


def hand3d(finger, rng):
    """A rough 3D hand pinching the thumb against the index (8) or middle (12) finger."""
    p = np.zeros((21, 3))
    for base, at in KNUCKLES.items():
        for joint in range(4):  # straight fingers
            p[base + joint] = np.array(at) + np.array([0.02, 0.28, 0.03]) * joint
    meeting = np.array([0.35, 1.35, 0.55]) if finger == 8 else np.array([0.1, 1.35, 0.6])
    meeting = meeting + rng.normal(0, 0.05, 3)
    base = p[finger - 3]
    p[finger - 2], p[finger - 1] = base + [0, 0.3, 0.15], (base + [0, 0.3, 0.15] + meeting) / 2 + [0, 0.08, 0]
    p[finger] = meeting + rng.normal(0, 0.04, 3)
    p[1], p[2], p[3], p[4] = (0.29, 0.29, 0.12), (0.5, 0.55, 0.3), (0.5, 0.95, 0.45), meeting
    return p


def hands(count, seed, low=-90, high=90, noise=0.02):
    rng = np.random.default_rng(seed)
    is_index = np.arange(count) % 2 == 0
    made = [
        turned(hand3d(8 if i else 12, rng), rng.uniform(low, high), rng.uniform(-25, 25)) + rng.normal(0, noise, (21, 3))
        for i in is_index
    ]
    return np.array(made), is_index


@pytest.fixture(scope="module")
def model():
    return train(*hands(400, seed=1))


def test_measurements_ignore_angle_position_size_and_side():
    one = hand3d(8, np.random.default_rng(0))[None]
    reference = shape_of(one)
    assert reference.shape == (1, 81)
    for changed in (turned(one[0], 70, 30)[None], one * 0.09, one + [3.0, -2.0, 1.0], one * [-1, 1, 1]):
        assert shape_of(changed) == pytest.approx(reference, abs=1e-4)


def test_it_learns_both_fingers_at_every_angle(model):
    for low, high in ((-90, -45), (-45, 45), (45, 90)):
        points, is_index = hands(200, seed=2, low=low, high=high)
        assert np.mean((model.which(points) > 0) == is_index) > 0.97


def test_it_works_at_angles_it_was_not_taught():
    model = train(*hands(400, seed=3, low=-30, high=30))
    points, is_index = hands(200, seed=4, low=60, high=100)
    assert np.mean((model.which(points) > 0) == is_index) > 0.95


def test_answers_stay_between_minus_one_and_one(model):
    answers = model.which(np.random.default_rng(5).normal(size=(50, 21, 3)))
    assert np.isfinite(answers).all()
    assert (np.abs(answers) <= 1).all()


def test_a_collapsed_hand_does_not_break_it(model):
    assert np.isfinite(model.which(np.zeros((1, 21, 3)))).all()


def test_a_saved_model_gives_the_same_answers(model, tmp_path):
    path = tmp_path / "new" / "hand.npz"
    model.save(path)
    again, problem = load_model(path)
    assert problem is None
    with np.load(path) as d:
        assert sum(d[name].size for name in d.files) < 5000  # weights only, no room for a picture
    points, _ = hands(20, seed=6)
    assert again.which(points) == pytest.approx(model.which(points))


def test_a_missing_or_broken_file_is_not_fatal(tmp_path):
    assert load_model(tmp_path / "none.npz") == (None, None)
    broken = tmp_path / "broken.npz"
    for content in (b"", b"not a model", b"PK\x03\x04 cut off"):
        broken.write_bytes(content)
        model, problem = load_model(broken)
        assert model is None
        assert "--teach" in problem


def test_an_older_version_asks_to_be_taught_again(model, tmp_path, monkeypatch):
    path = tmp_path / "hand.npz"
    monkeypatch.setattr("wisp.hand_model.VERSION", 0)
    model.save(path)
    monkeypatch.undo()
    assert load_model(path)[0] is None
    assert isinstance(model, HandModel)


def test_a_model_with_the_wrong_shape_is_refused(tmp_path):
    path = tmp_path / "hand_model.npz"
    np.savez(path, version=VERSION, mean=np.zeros(3), spread=np.ones(3), w1=np.zeros((2, 2)), b1=0, w2=np.zeros(1), b2=0)
    model, problem = load_model(path)
    assert model is None and "could not be read" in problem
    np.save(tmp_path / "plain.npy", np.zeros(3))
    (tmp_path / "plain.npy").replace(path)
    assert load_model(path)[0] is None
