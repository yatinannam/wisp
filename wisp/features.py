"""Turns 21 landmarks into the few measurements the gestures need."""

import math
from dataclasses import dataclass

import numpy as np

WRIST, THUMB_TIP = 0, 4
INDEX_MIDDLE_JOINT, INDEX_TIP = 6, 8
MIDDLE_KNUCKLE, MIDDLE_MIDDLE_JOINT, MIDDLE_TIP = 9, 10, 12
PALM = [0, 5, 9, 13, 17]
FINGERTIPS = [8, 12, 16, 20]

# Fingertip distance from the wrist compared with the middle joint's. Public
# test photos gave 0.61 to 0.68 for curled fingers and 1.32 to 1.38 for straight.
CURLED_BELOW, STRAIGHT_ABOVE = 0.85, 1.15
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
    index_grip: np.ndarray  # halfway between thumb tip and index tip
    middle_grip: np.ndarray
    straight_fingers: int  # 0 to 4, without the thumb
    fingertips: np.ndarray  # the middle of the four fingertips
    lean: float  # degrees the hand leans to the person's right, 0 when upright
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

    xy = points.tolist()  # plain numbers are much faster than NumPy for single distances

    def distance(a, b):
        return math.dist(xy[a], xy[b])

    def is_curled(tip, middle_joint):
        return distance(tip, WRIST) < CURLED_BELOW * distance(middle_joint, WRIST)

    tips = hand.points[[THUMB_TIP, INDEX_TIP, MIDDLE_TIP], :2]
    scale = max(distance(WRIST, MIDDLE_KNUCKLE), 1e-3)
    up = points[MIDDLE_KNUCKLE] - points[WRIST]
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
        index_grip=(points[THUMB_TIP] + points[INDEX_TIP]) / 2,
        middle_grip=(points[THUMB_TIP] + points[MIDDLE_TIP]) / 2,
        straight_fingers=sum(
            distance(tip, WRIST) > STRAIGHT_ABOVE * distance(tip - 2, WRIST) for tip in FINGERTIPS
        ),
        fingertips=points[FINGERTIPS].mean(axis=0),
        lean=math.degrees(math.atan2(up[0], -up[1])),
        index_curled=is_curled(INDEX_TIP, INDEX_MIDDLE_JOINT),
        middle_curled=is_curled(MIDDLE_TIP, MIDDLE_MIDDLE_JOINT),
        fingers_in_view=bool(((tips > EDGE) & (tips < 1 - EDGE)).all()),
    )
