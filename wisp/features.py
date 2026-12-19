"""Turns 21 landmarks into the few measurements the gestures need."""

from dataclasses import dataclass

import numpy as np

WRIST, THUMB_TIP = 0, 4
INDEX_KNUCKLE, INDEX_MIDDLE_JOINT, INDEX_TIP = 5, 6, 8
MIDDLE_KNUCKLE = 9
PALM = [0, 5, 9, 13, 17]

# Fingertip distance from the wrist compared with the middle joint's. Public
# test photos gave 0.61 to 0.68 for curled fingers and 1.32 to 1.38 for straight.
CURLED_BELOW = 0.85


@dataclass(frozen=True)
class Features:
    pinch: float  # thumb tip to index tip, in hand sizes
    scale: float  # hand size in frame heights
    palm: np.ndarray  # x, y in frame heights, as the person sees them: x grows to their right
    knuckle: np.ndarray
    index_curled: bool


def measure(hand, aspect):
    """`aspect` is frame width divided by height."""
    points = hand.points[:, :2].astype(float)
    # The camera faces the person, so left and right are swapped in its picture.
    points[:, 0] = (1 - points[:, 0]) * aspect

    def distance(a, b):
        return float(np.linalg.norm(points[a] - points[b]))

    scale = max(distance(WRIST, MIDDLE_KNUCKLE), 1e-3)
    return Features(
        pinch=distance(THUMB_TIP, INDEX_TIP) / scale,
        scale=scale,
        palm=points[PALM].mean(axis=0),
        knuckle=points[INDEX_KNUCKLE],
        index_curled=distance(INDEX_TIP, WRIST) < CURLED_BELOW * distance(INDEX_MIDDLE_JOINT, WRIST),
    )
