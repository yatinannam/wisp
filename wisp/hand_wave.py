"""Notices an open hand waving to the left or right.

A waving hand is so fast that it blurs, and the camera loses it for up to a third of a
second in the middle of the wave. So a wave is judged by where the hand was before and
after, as long as it was already on its way when it disappeared.
"""

from collections import deque

import numpy as np

STRAIGHT_FINGERS = 3
BRIDGE_S = 0.4  # longest gap to look past
OUT_OF_SIGHT_S = 0.1  # a longer gap than this between two frames means the hand was lost
TOP_SPEED = 16.0  # hand sizes per second. Anything faster is a tracking mistake.
ON_ITS_WAY = 3.5  # speed before a gap that shows a wave had already begun
MOSTLY = 0.35  # share of frames that may look pinched, because blur does that
CAME_BACK = 0.6  # hand sizes towards the start before the same wave counts again
OTHER_WAY_S = 1.2  # bringing the hand back looks like a wave the other way


class WaveDetector:
    def __init__(self, settings):
        self.settings = settings
        self._path = deque()  # time, palm, hand size, straight fingers, pinched
        self._last_wave = None  # time, 1 for right or -1 for left
        self._farthest = 0.0  # how far the last wave went
        self._came_back = 0.0  # and how far the hand has returned since, in hand sizes

    def update(self, now, f, pinched=False):
        """"left", "right" or None, from the person's point of view. `f` is None without a hand."""
        if f is None:
            return None
        if self._path and not self._is_same_movement(now, f):
            self._path.clear()
        self._path.append((now, f.palm, f.scale, f.straight_fingers, pinched))
        while self._seconds_in_view() > self.settings.wave_ms / 1000:
            self._path.popleft()
        if self._last_wave is not None:
            along = self._last_wave[1] * f.palm[0]
            self._farthest = max(self._farthest, along)
            self._came_back = max(self._came_back, (self._farthest - along) / f.scale)
        if len(self._path) < 4:
            return None

        _, palms, sizes, straight, pinches = zip(*self._path)
        size = np.median(sizes)
        across, down = (palms[-1] - palms[0]) / size
        if (
            abs(across) < self.settings.wave_distance
            or abs(across) < 2 * abs(down)
            or np.mean(straight) < STRAIGHT_FINGERS
            or np.mean(pinches) > MOSTLY
        ):
            return None
        direction = 1 if across > 0 else -1
        if not self._may_wave(now, direction):
            return None
        self._last_wave, self._came_back = (now, direction), 0.0
        self._farthest = direction * f.palm[0]
        self._path.clear()
        return "right" if direction > 0 else "left"

    def _seconds_in_view(self):
        """Length of the path, not counting the time the hand was out of sight."""
        times = [p[0] for p in self._path]
        return sum(min(b - a, OUT_OF_SIGHT_S) for a, b in zip(times, times[1:]))

    def _is_same_movement(self, now, f):
        last_time, last_palm = self._path[-1][:2]
        gap = now - last_time
        if gap <= 0 or gap > BRIDGE_S:
            return False
        step = (f.palm - last_palm) / f.scale
        if np.linalg.norm(step) / gap > TOP_SPEED:
            return False
        if gap < OUT_OF_SIGHT_S or np.linalg.norm(step) < 0.5:
            return True
        # It jumped while out of sight. Only believe that if it was already heading there.
        if len(self._path) < 3:
            return False
        earlier_time, earlier_palm = self._path[-3][:2]
        speed = (last_palm[0] - earlier_palm[0]) / f.scale / max(last_time - earlier_time, 1e-3)
        return speed * np.sign(step[0]) > ON_ITS_WAY

    def _may_wave(self, now, direction):
        if self._last_wave is None:
            return True
        last_time, last_direction = self._last_wave
        if direction != last_direction:
            return now - last_time >= OTHER_WAY_S
        return self._came_back >= CAME_BACK
