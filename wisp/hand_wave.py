"""Notices an open hand waving to the left or right.

The limits come from 950 seconds of normal use without any waves. With the fingers
straight, the hand never moved more than 1.04 hand sizes sideways in a third of a second.
"""

from collections import deque

import numpy as np

STRAIGHT_FINGERS = 3
FORGET_AFTER_S = 0.15  # a hand that was gone this long may be somewhere else now
JUMP = 1.0  # hand sizes between two frames, too far even for a fast wave
REST_S = 0.25  # after a wave, the hand must rest this long before the next one
REST_SPEED = 1.0  # hand sizes per second


class WaveDetector:
    def __init__(self, settings):
        self.settings = settings
        self._path = deque()  # time, palm, hand size, straight fingers
        self._has_rested = True
        self._resting_since = None

    def forget(self):
        self._path.clear()

    def update(self, now, f):
        """"left", "right" or None, from the person's point of view. `f` is None without a hand."""
        if f is None:
            return None
        if self._path:
            last_time, last_palm = self._path[-1][:2]
            jumped = np.linalg.norm(f.palm - last_palm) / f.scale > JUMP
            if jumped or now - last_time > FORGET_AFTER_S:
                self._path.clear()
        self._path.append((now, f.palm, f.scale, f.straight_fingers))
        while now - self._path[0][0] > self.settings.wave_ms / 1000:
            self._path.popleft()
        if len(self._path) < 4:
            return None

        times, palms, sizes, straight = zip(*self._path)
        across, down = (palms[-1] - palms[0]) / np.median(sizes)
        if not self._has_rested:
            # Bringing the hand back looks like a wave the other way.
            self._wait_for_rest(now, np.hypot(across, down) / (times[-1] - times[0]))
            return None
        if (
            abs(across) < self.settings.wave_distance
            or abs(across) < 2 * abs(down)
            or np.mean(straight) < STRAIGHT_FINGERS
        ):
            return None
        self._has_rested, self._resting_since = False, None
        return "right" if across > 0 else "left"

    def _wait_for_rest(self, now, speed):
        if speed > REST_SPEED:
            self._resting_since = None
        elif self._resting_since is None:
            self._resting_since = now
        elif now - self._resting_since >= REST_S:
            self._has_rested = True
