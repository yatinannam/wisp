"""Made-up hands for tests.

`at` is where the person sees their hand: x grows to their right. A camera faces
the person, so its picture is the other way round, and hand() returns that.
"""

import numpy as np

from wisp.features import Features, which_finger
from wisp.tracker import Hand

ASPECT = 4 / 3


def hand(pinch=1.0, at=(0.5, 0.5), size=0.3, curled=False, side="Right", aspect=ASPECT, middle=None):
    """An upright hand. `size` is wrist to middle knuckle in frame heights.

    `middle` is the gap between thumb and middle finger. Without it the middle
    finger stays out of the way. With it, the thumb goes to the middle finger
    unless `pinch` is also closed.
    """
    p = np.zeros((21, 2))
    # In hand sizes, from the palm centre, y down.
    wrist, middle_knuckle = np.array([0, 0.6]), np.array([0, -0.4])
    p[0], p[9] = wrist, middle_knuckle
    p[5], p[13], p[17] = (0.3, -0.35), (-0.25, -0.33), (-0.45, -0.2)
    p[6] = (0.35, -0.75)
    p[8] = (0.25, 0.1) if curled else (0.45, -1.0)
    p[4] = p[8] + np.array([0.0, pinch])
    p[10] = (0.05, -0.85)
    p[12] = (-0.6, -1.3)
    if middle is not None and pinch < 0.35:
        p[12] = p[4] + np.array([-middle, 0.0])
    elif middle is not None:
        p[12] = (-0.02, -0.8)
        p[4] = p[12] + np.array([0.0, middle])
    points = np.zeros((21, 3), np.float32)
    points[:, 0] = 1 - (at[0] + p[:, 0] * size / aspect)
    points[:, 1] = at[1] + p[:, 1] * size
    return Hand(points, side, 0.95)


def features(pinch=1.0, at=(0.5, 0.5), scale=0.3, curled=False, middle=1.0, middle_curled=False, in_view=True,
             grip=None, straight=2, lean=0.0):
    return Features(
        pinch=pinch,
        middle_pinch=middle,
        which=which_finger(pinch, middle),
        scale=scale,
        palm=np.array(at, float),
        index_grip=np.array(at if grip is None else grip, float),
        middle_grip=np.array(at if grip is None else grip, float),
        straight_fingers=straight,
        fingertips=np.array(at, float) + scale * 1.7 * np.array([np.sin(np.radians(lean)), -np.cos(np.radians(lean))]),
        lean=lean,
        index_curled=curled,
        middle_curled=middle_curled,
        fingers_in_view=in_view,
    )


def open_hand(at=(0.5, 0.5), size=0.2, side="Right", aspect=ASPECT, lean=0.0):
    """All four fingers straight, as in a wave. `lean` turns it around the wrist, in degrees to the right."""
    found = hand(1.0, at, size, side=side, aspect=aspect)
    for base, (x, y) in {5: (0.3, -0.35), 9: (0, -0.4), 13: (-0.25, -0.33), 17: (-0.45, -0.2)}.items():
        for joint in range(4):
            found.points[base + joint, 0] = 1 - (at[0] + x * size / aspect)
            found.points[base + joint, 1] = at[1] + (y - 0.3 * joint) * size
    found.points[4, 0] = 1 - (at[0] + 0.8 * size / aspect)
    angle = np.radians(-lean)  # the camera's picture is mirrored
    turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    flat = found.points[:, :2] * (aspect, 1)
    found.points[:, :2] = ((flat - flat[0]) @ turn.T + flat[0]) / (aspect, 1)
    return found
