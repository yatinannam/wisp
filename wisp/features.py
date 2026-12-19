"""Turns 21 landmarks into the few measurements the gestures need."""

from dataclasses import dataclass

import numpy as np

WRIST, THUMB_TIP = 0, 4
INDEX_KNUCKLE, INDEX_MIDDLE_JOINT, INDEX_TIP = 5, 6, 8
MIDDLE_KNUCKLE, MIDDLE_MIDDLE_JOINT, MIDDLE_TIP = 9, 10, 12
PALM = [0, 5, 9, 13, 17]

# Fingertip distance from the wrist compared with the middle joint's. Public
# test photos gave 0.61 to 0.68 for curled fingers and 1.32 to 1.38 for straight.
CURLED_BELOW = 0.85
# In recordings, whole pinches split into two groups on either side of this difference.
EVEN = 0.03
EDGE = 0.01  # this close to the edge of the picture, a fingertip is a guess


@dataclass(frozen=True)
class Features:
    pinch: float  # thumb tip to index tip, in hand sizes
    middle_pinch: float  # thumb tip to middle tip, in hand sizes
    scale: float  # hand size in frame heights
    palm: np.ndarray  # x, y in frame heights, as the person sees them: x grows to their right
    which: float  # 1 means surely the index finger, -1 surely the middle finger
    centre: np.ndarray  # between wrist and knuckles, which moves less when the hand tilts
    knuckle: np.ndarray
    wrist_in_view: bool  # outside the picture, the wrist is only a guess
    index_curled: bool
    middle_curled: bool
    fingers_in_view: bool  # thumb, index and middle fingertips


def which_finger(index_gap, middle_gap):
    """Judge one frame by distance alone. Both fingers equally close counts as the index finger."""
    return float(np.clip((middle_gap - index_gap + EVEN) / 0.2, -1, 1))


def measure(hand, aspect, model=None):
    """`aspect` is frame width divided by height. `model` is a trained HandModel, if there is one."""
    points = hand.points[:, :2].astype(float)
    # The camera faces the person, so left and right are swapped in its picture.
    points[:, 0] = (1 - points[:, 0]) * aspect

    def distance(a, b):
        return float(np.linalg.norm(points[a] - points[b]))

    def is_curled(tip, middle_joint):
        return distance(tip, WRIST) < CURLED_BELOW * distance(middle_joint, WRIST)

    tips = hand.points[[THUMB_TIP, INDEX_TIP, MIDDLE_TIP], :2]
    scale = max(distance(WRIST, MIDDLE_KNUCKLE), 1e-3)
    index_gap = distance(THUMB_TIP, INDEX_TIP) / scale
    middle_gap = distance(THUMB_TIP, MIDDLE_TIP) / scale
    if model is not None and hand.world is not None:
        which = float(model.which(hand.world[None])[0])
    else:
        which = which_finger(index_gap, middle_gap)
    return Features(
        pinch=index_gap,
        middle_pinch=middle_gap,
        which=which,
        scale=scale,
        palm=points[PALM].mean(axis=0),
        centre=(points[WRIST] + points[PALM[1:]].mean(axis=0)) / 2,
        wrist_in_view=bool(((hand.points[WRIST, :2] > 0) & (hand.points[WRIST, :2] < 1)).all()),
        knuckle=points[INDEX_KNUCKLE],
        index_curled=is_curled(INDEX_TIP, INDEX_MIDDLE_JOINT),
        middle_curled=is_curled(MIDDLE_TIP, MIDDLE_MIDDLE_JOINT),
        fingers_in_view=bool(((tips > EDGE) & (tips < 1 - EDGE)).all()),
    )
