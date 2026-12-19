from dataclasses import replace

import numpy as np
import pytest

from tests.hands import ASPECT, hand
from wisp.features import measure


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
    assert found.knuckle[0] > found.palm[0]


def test_moving_right_counts_as_right():
    """The camera faces the person, so its picture has to be mirrored."""
    raw = hand(at=(0.5, 0.5))
    further_right = hand(at=(0.6, 0.5))
    assert further_right.points[0, 0] < raw.points[0, 0]
    assert measure(further_right, ASPECT).palm[0] > measure(raw, ASPECT).palm[0]


def test_palm_does_not_move_when_the_fingers_do():
    opened, pinched = measure(hand(pinch=1.0), ASPECT), measure(hand(pinch=0.1), ASPECT)
    assert opened.palm == pytest.approx(pinched.palm)


def tilted(degrees):
    """The hand turned around its wrist, like a tilt without moving the arm."""
    found = hand()
    points = found.points[:, :2] * (ASPECT, 1)
    angle = np.radians(degrees)
    turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    found.points[:, :2] = ((points - points[0]) @ turn.T + points[0]) / (ASPECT, 1)
    return measure(found, ASPECT)


def test_turning_the_wrist_moves_the_hand_centre_less_than_the_palm():
    straight, turned = tilted(0), tilted(15)
    centre = np.linalg.norm(turned.centre - straight.centre)
    palm = np.linalg.norm(turned.palm - straight.palm)
    assert centre < 0.7 * palm


def test_moving_the_whole_hand_moves_the_centre_just_as_far():
    here, there = measure(hand(at=(0.4, 0.5)), ASPECT), measure(hand(at=(0.6, 0.5)), ASPECT)
    assert there.centre - here.centre == pytest.approx(there.palm - here.palm, abs=1e-6)


def test_a_wrist_below_the_picture_is_noticed():
    assert measure(hand(at=(0.5, 0.5)), ASPECT).wrist_in_view
    assert not measure(hand(at=(0.5, 0.9)), ASPECT).wrist_in_view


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
