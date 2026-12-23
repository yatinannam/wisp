"""Turns 21 landmarks into the few measurements the gestures need."""

import math
from dataclasses import dataclass

import numpy as np

WRIST, THUMB_TIP = 0, 4
INDEX_TIP = 8
MIDDLE_KNUCKLE, MIDDLE_TIP = 9, 12
PALM = [0, 5, 9, 13, 17]
FINGERTIPS = [8, 12, 16, 20]
# The three outer joints of the thumb and the finger. Their middle shakes 27% less than that of the tips.
INDEX_GRIP, MIDDLE_GRIP = [2, 3, 4, 6, 7, 8], [2, 3, 4, 10, 11, 12]

# Fingertip distance from the wrist compared with the middle joint's. Public
# test photos gave 0.61 to 0.68 for curled fingers and 1.32 to 1.38 for straight.
CURLED_BELOW, STRAIGHT_ABOVE = 0.85, 1.15
# Pointing: the index finger is straight, and the middle and ring finger are folded. A public photo gave
# 1.33 and 0.6. While pointing, the index finger may bend more than otherwise.
POINTS_ABOVE, FOLDED_BELOW = 1.05, 1.0
# A finger verdict above this means the index finger. It is not 0, because a wrong left
# click does more harm than a wrong right-click, and hardly any index pinch scores lower.
INDEX_ABOVE = 0.3
# The middle finger's gap minus the index finger's, and the verdict from distance alone.
# In recordings, whole pinches split into two groups on either side of -0.03.
GAP_DIFFERENCE, VERDICT = (-0.23, -0.03, 0.17), (-1, INDEX_ABOVE, 1)
EDGE = 0.01  # this close to the edge of the picture, a fingertip is a guess


@dataclass(frozen=True)
class Features:
    pinch: float  # thumb tip to index tip, in hand sizes
    middle_pinch: float  # thumb tip to middle tip, in hand sizes
    scale: float  # hand size in frame heights
    palm: np.ndarray  # x, y in frame heights, as the person sees them: x grows to their right
    which: float  # 1 means surely the index finger, -1 surely the middle finger. See INDEX_ABOVE.
    index_grip: np.ndarray  # where thumb and index finger meet, the middle of their outer joints
    middle_grip: np.ndarray
    straight_fingers: int  # 0 to 4, without the thumb
    fingertips: np.ndarray  # the middle of the four fingertips
    lean: float  # degrees the hand leans to the person's right, 0 when upright
    is_fist: bool
    index_curled: bool
    middle_curled: bool
    fingers_in_view: bool  # thumb, index and middle fingertips
    tips_apart: float  # index tip to middle tip, in hand sizes
    is_pointing: bool  # only the index finger is straight. The little finger does not matter.
    knuckle: np.ndarray  # the middle of the index finger's two lower joints
    finger: np.ndarray  # the middle of its three upper ones
    # The two gaps as the tracker guesses them in 3D. Noisy, but fingers cannot hide behind each other there.
    pinch_3d: float | None = None
    middle_pinch_3d: float | None = None


def which_finger(index_gap, middle_gap):
    """Judge one frame by distance alone. Both fingers equally close counts as the index finger."""
    return float(np.interp(middle_gap - index_gap, GAP_DIFFERENCE, VERDICT))


def measure(hand, aspect, model=None):
    """`aspect` is frame width divided by height. `model` is a trained HandModel, if there is one."""
    points = hand.points[:, :2].astype(float)
    # The camera faces the person, so left and right are swapped in its picture.
    points[:, 0] = (1 - points[:, 0]) * aspect

    xy = points.tolist()  # plain numbers are much faster than NumPy for single distances

    def distance(a, b):
        return math.dist(xy[a], xy[b])

    # For each finger without the thumb: how far the tip is from the wrist, compared with the middle joint
    reach = [distance(tip, WRIST) / max(distance(tip - 2, WRIST), 1e-6) for tip in FINGERTIPS]
    tips = hand.points[[THUMB_TIP, INDEX_TIP, MIDDLE_TIP], :2]
    scale = max(distance(WRIST, MIDDLE_KNUCKLE), 1e-3)
    up = points[MIDDLE_KNUCKLE] - points[WRIST]
    index_gap = distance(THUMB_TIP, INDEX_TIP) / scale
    middle_gap = distance(THUMB_TIP, MIDDLE_TIP) / scale
    which = by_distance = which_finger(index_gap, middle_gap)
    if model is not None and hand.world is not None:
        which = float(model.which(hand.world[None])[0])
        if by_distance < INDEX_ABOVE:
            # The middle finger is closer. That never happened in an index finger pinch while teaching.
            which = min(which, by_distance)
    index_3d = middle_3d = None
    if hand.world is not None:
        needed = [THUMB_TIP, INDEX_TIP, MIDDLE_TIP, WRIST, MIDDLE_KNUCKLE, INDEX_TIP - 2]
        thumb, index, middle, wrist, knuckle, joint = hand.world[needed].tolist()
        size = max(math.dist(wrist, knuckle), 1e-6)
        index_3d, middle_3d = math.dist(thumb, index) / size, math.dist(thumb, middle) / size
    index_reach = reach[0]
    if hand.world is not None:  # a finger that points at the camera looks short in the picture
        index_reach = max(index_reach, math.dist(index, wrist) / max(math.dist(joint, wrist), 1e-6))
    return Features(
        pinch=index_gap,
        middle_pinch=middle_gap,
        which=which,
        scale=scale,
        palm=points[PALM].mean(axis=0),
        index_grip=points[INDEX_GRIP].mean(axis=0),
        middle_grip=points[MIDDLE_GRIP].mean(axis=0),
        straight_fingers=sum(r > STRAIGHT_ABOVE for r in reach),
        fingertips=points[FINGERTIPS].mean(axis=0),
        lean=math.degrees(math.atan2(up[0], -up[1])),
        is_fist=max(reach) < CURLED_BELOW,
        index_curled=reach[0] < CURLED_BELOW,
        middle_curled=reach[1] < CURLED_BELOW,
        fingers_in_view=bool(((tips > EDGE) & (tips < 1 - EDGE)).all()),
        tips_apart=distance(INDEX_TIP, MIDDLE_TIP) / scale,
        is_pointing=index_reach > POINTS_ABOVE and max(reach[1:3]) < FOLDED_BELOW,
        knuckle=points[5:7].mean(axis=0),
        finger=points[6:9].mean(axis=0),
        pinch_3d=index_3d,
        middle_pinch_3d=middle_3d,
    )
