from dataclasses import replace

import numpy as np
import pytest

from tests.hands import ASPECT, fist, hand, open_hand, posed_hand
from wisp.features import INDEX_ABOVE, measure, which_finger


@pytest.mark.parametrize("size", [0.15, 0.3, 0.6])
def test_pinch_does_not_depend_on_distance_from_the_camera(size):
    assert measure(hand(pinch=0.3, size=size), ASPECT).pinch == pytest.approx(0.3, abs=0.01)


@pytest.mark.parametrize("aspect", [1.0, 4 / 3, 16 / 9])
def test_frame_shape_does_not_stretch_distances(aspect):
    found = measure(hand(size=0.3, aspect=aspect), aspect)
    assert found.scale == pytest.approx(0.3, abs=0.001)
    sideways = hand(size=0.3, aspect=aspect)
    sideways.points[4] = sideways.points[8] + [0.3 * 0.2 / aspect, 0, 0]
    assert measure(sideways, aspect).pinch == pytest.approx(0.2, abs=0.01)


def test_anchor_points_are_in_frame_heights():
    found = measure(hand(at=(0.5, 0.5)), ASPECT)
    assert found.palm[0] == pytest.approx(0.5 * ASPECT, abs=0.05)
    assert found.palm[1] == pytest.approx(0.5, abs=0.05)


def test_moving_right_counts_as_right():
    """The camera faces the person, so its picture has to be mirrored."""
    raw = hand(at=(0.5, 0.5))
    further_right = hand(at=(0.6, 0.5))
    assert further_right.points[0, 0] < raw.points[0, 0]
    assert measure(further_right, ASPECT).palm[0] > measure(raw, ASPECT).palm[0]


def test_palm_does_not_move_when_the_fingers_do():
    opened, pinched = measure(hand(pinch=1.0), ASPECT), measure(hand(pinch=0.1), ASPECT)
    assert opened.palm == pytest.approx(pinched.palm)


def bent(degrees):
    """A resting wrist that bends sideways in the picture, so only the fingers travel."""
    found = hand(pinch=0.1)
    points = found.points[:, :2] * (ASPECT, 1)
    angle = np.radians(degrees)
    turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    found.points[:, :2] = ((points - points[0]) @ turn.T + points[0]) / (ASPECT, 1)
    return measure(found, ASPECT)


def test_the_grip_moves_most_when_only_the_wrist_bends():
    straight, after = bent(0), bent(15)
    grip = np.linalg.norm(after.index_grip - straight.index_grip)
    palm = np.linalg.norm(after.palm - straight.palm)
    assert grip > 1.5 * palm


def test_each_finger_has_its_own_grip():
    found = measure(hand(pinch=0.1, middle=0.5), ASPECT)
    assert found.index_grip != pytest.approx(found.middle_grip, abs=0.01)


def test_moving_the_whole_hand_moves_the_grip_just_as_far():
    here, there = measure(hand(at=(0.4, 0.5)), ASPECT), measure(hand(at=(0.6, 0.5)), ASPECT)
    assert there.index_grip - here.index_grip == pytest.approx(there.palm - here.palm, abs=1e-6)


@pytest.mark.parametrize("lean", [-40, -15, 0, 15, 40])
def test_leaning_is_measured_from_the_persons_side(lean):
    found = measure(open_hand(lean=lean), ASPECT)
    assert found.lean == pytest.approx(lean, abs=1)
    upright = measure(open_hand(), ASPECT)
    assert np.sign(round(found.fingertips[0] - upright.fingertips[0], 3)) == np.sign(lean)


def test_poses_are_told_apart():
    poses = {"open": open_hand(), "two": posed_hand((0, 1)), "fist": fist(), "one": posed_hand((0,)), "three": posed_hand((0, 1, 2))}
    found = {name: measure(h, ASPECT) for name, h in poses.items()}
    assert [name for name, f in found.items() if f.is_fist] == ["fist"]


def test_straight_fingers_are_counted():
    assert measure(open_hand(), ASPECT).straight_fingers == 4
    assert measure(hand(curled=True), ASPECT).straight_fingers < 3


def test_a_fist_is_curled_and_a_pinch_is_not():
    assert measure(hand(pinch=0.2, curled=True), ASPECT).index_curled
    assert not measure(hand(pinch=0.1), ASPECT).index_curled


def test_middle_pinch_is_measured_separately():
    found = measure(hand(middle=0.15), ASPECT)
    assert found.middle_pinch == pytest.approx(0.15, abs=0.01)
    assert found.pinch > 0.35
    assert not found.middle_curled


def test_fingertips_outside_the_picture_are_noticed():
    assert measure(hand(at=(0.5, 0.5)), ASPECT).fingers_in_view
    assert not measure(hand(at=(0.97, 0.5)), ASPECT).fingers_in_view
    assert not measure(hand(at=(0.5, 0.2)), ASPECT).fingers_in_view


def test_a_wrist_below_the_picture_is_fine():
    """The elbow rests on the desk, so the wrist is often cut off."""
    assert measure(hand(at=(0.5, 0.9)), ASPECT).fingers_in_view


class AlwaysMiddle:
    def which(self, points):
        return np.full(len(points), -0.9)


def test_a_trained_model_decides_which_finger_when_there_is_one():
    plain = hand(pinch=0.1)
    with_3d = replace(plain, world=np.zeros((21, 3), np.float32))
    assert measure(with_3d, ASPECT).which > 0
    assert measure(with_3d, ASPECT, AlwaysMiddle()).which == pytest.approx(-0.9)
    assert measure(plain, ASPECT, AlwaysMiddle()).which > 0  # no 3D points, so judge by distance


def test_a_collapsed_hand_does_not_divide_by_zero():
    flat = hand()
    flat.points[:] = 0.5
    assert measure(flat, ASPECT).scale > 0


class Insists:
    """A trained model that always gives the same answer."""

    def __init__(self, answer):
        self.answer = answer

    def which(self, points):
        return np.array([self.answer])


def with_world(found):
    return replace(found, world=np.zeros((21, 3), np.float32))


def test_the_middle_finger_being_closer_overrules_the_model():
    """Recorded: a middle finger tap that the model took for the index finger, which clicked."""
    closer = with_world(hand(pinch=0.21, middle=0.13))
    assert measure(closer, ASPECT, Insists(0.7)).which < INDEX_ABOVE


def test_the_index_finger_being_closer_proves_nothing():
    """Seen from the side, the index finger often looks closer in a middle finger pinch."""
    closer = with_world(hand(pinch=0.15))
    assert measure(closer, ASPECT, Insists(-0.7)).which == pytest.approx(-0.7)


def test_without_a_model_the_closer_finger_decides_and_a_tie_is_the_index_finger():
    assert which_finger(0.15, 0.40) > 0.8
    assert which_finger(0.15, 0.15) > INDEX_ABOVE
    assert which_finger(0.20, 0.14) < INDEX_ABOVE
    assert which_finger(0.45, 0.15) < -0.8


def test_the_grip_is_steadier_than_the_fingertips():
    rng, still = np.random.default_rng(0), hand(0.1)
    grips, tips = [], []
    for _ in range(300):
        shaky = replace(still, points=still.points + rng.normal(0, 0.003, still.points.shape).astype(np.float32))
        grips.append(measure(shaky, ASPECT).index_grip)
        tips.append(shaky.points[[4, 8], :2].mean(axis=0))
    assert np.std(grips, axis=0)[1] < 0.75 * np.std(tips, axis=0)[1]
