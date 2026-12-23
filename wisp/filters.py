"""One Euro filter: steady when still, quick when moving.

Method: Casiez, Roussel and Vogel, "1 Euro Filter", CHI 2012.
"""

import math

import numpy as np

SPEED_CUTOFF = 3.0  # Hz. The authors suggest 1, but then it takes 0.16 s to notice that a hand has started to move.


class OneEuroFilter:
    """Filters a point. Both axes share one speed, so diagonals are not bent."""

    def __init__(self, min_cutoff, beta):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self._time = self._value = self._velocity = None

    def __call__(self, now, value):
        if self._time is None:
            self._time, self._value, self._velocity = now, value, np.zeros_like(value)
            return value
        step = now - self._time
        if step <= 0:
            return self._value
        velocity = (value - self._value) / step
        self._velocity += _weight(SPEED_CUTOFF, step) * (velocity - self._velocity)
        cutoff = self.min_cutoff + self.beta * float(np.linalg.norm(self._velocity))
        self._value = self._value + _weight(cutoff, step) * (value - self._value)
        self._time = now
        return self._value


def _weight(cutoff, step):
    return 1 / (1 + 1 / (2 * math.pi * cutoff * step))
