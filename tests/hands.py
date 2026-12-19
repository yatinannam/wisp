"""Made-up hands for tests.

`at` is where the person sees their hand: x grows to their right. A camera faces
the person, so its picture is the other way round, and hand() returns that.
"""

import numpy as np

from wisp.features import Features
from wisp.tracker import Hand

ASPECT = 4 / 3


def hand(pinch=1.0, at=(0.5, 0.5), size=0.3, curled=False, side="Right", aspect=ASPECT):
    """An upright hand. `size` is wrist to middle knuckle in frame heights."""
    p = np.zeros((21, 2))
    # In hand sizes, from the palm centre, y down.
    wrist, middle_knuckle = np.array([0, 0.6]), np.array([0, -0.4])
    p[0], p[9] = wrist, middle_knuckle
    p[5], p[13], p[17] = (0.3, -0.35), (-0.25, -0.33), (-0.45, -0.2)
    p[6] = (0.35, -0.75)
    p[8] = (0.25, 0.1) if curled else (0.45, -1.0)
    p[4] = p[8] + np.array([0.0, pinch])
    points = np.zeros((21, 3), np.float32)
    points[:, 0] = 1 - (at[0] + p[:, 0] * size / aspect)
    points[:, 1] = at[1] + p[:, 1] * size
    return Hand(points, side, 0.95)


def features(pinch=1.0, at=(0.5, 0.5), scale=0.3, curled=False):
    return Features(pinch=pinch, scale=scale, palm=np.array(at, float), knuckle=np.array(at, float), index_curled=curled)
