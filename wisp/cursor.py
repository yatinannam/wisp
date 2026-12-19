"""Turns hand movement into pointer positions, like a trackpad does."""

from collections import deque
from dataclasses import dataclass

import numpy as np

from wisp.filters import OneEuroFilter


@dataclass(frozen=True)
class Screen:
    left: int
    top: int
    width: int
    height: int

    def nearest(self, x, y):
        return (
            min(max(x, self.left), self.left + self.width - 1),
            min(max(y, self.top), self.top + self.height - 1),
        )


def clamp_to_screens(point, screens):
    """The closest position that is on a real screen."""
    x, y = point
    options = [s.nearest(x, y) for s in screens]
    return min(options, key=lambda o: (o[0] - x) ** 2 + (o[1] - y) ** 2)


class CursorMover:
    """Follows the hand from begin() to end(). Positions are in screen pixels."""

    def __init__(self, settings, screens):
        self.settings = settings
        self.screens = screens

    def begin(self, now, anchor, at):
        s = self.settings
        self._filter = OneEuroFilter(s.min_cutoff, s.beta)
        self._hand = self._filter(now, anchor)
        self._time = now
        self._target = self._shown = np.array(at, float)
        self._unit = min(self.screens, key=lambda screen: _gap(screen, at)).height
        self._history = deque([(now, self._shown)])

    def move(self, now, anchor, scale):
        """The new pointer position for a hand at `anchor`, `scale` frame heights in size."""
        hand, step = self._filter(now, anchor), now - self._time
        if step > 0:
            moved = (hand - self._hand) / scale
            gain = self._gain(float(np.linalg.norm(moved)) / step)
            wanted = self._target + moved * gain * self._unit
            self._target = np.array(clamp_to_screens(wanted, self.screens), float)
            self._hand, self._time = hand, now
            self._follow_target()
            # The rope would stop just short of an edge, so touch it when pushed against it.
            self._shown = np.where(self._target != wanted, self._target, self._shown)
            self._remember(now)
        return self._pixels()

    def end(self, now):
        """The final position. Opening the fingers nudges the hand, so undo small last-moment slips."""
        cut = now - self.settings.rewind_ms / 1000
        earlier = next((p for t, p in reversed(self._history) if t <= cut), self._history[0][1])
        if np.linalg.norm(self._shown - earlier) <= self.settings.rewind_max * self._unit:
            self._shown = earlier
        return self._pixels()

    def _gain(self, speed):
        s = self.settings
        part = min(max((speed - s.slow_below) / (s.fast_above - s.slow_below), 0), 1)
        return s.speed * (s.slow_gain + (s.fast_gain - s.slow_gain) * part)

    def _follow_target(self):
        """Trail the target on a short rope, so tiny wobbles do not reach the screen."""
        rope = self.settings.still_radius * self._unit
        gap = self._target - self._shown
        distance = float(np.linalg.norm(gap))
        if distance > rope:
            self._shown = self._target - gap / distance * rope

    def _remember(self, now):
        self._history.append((now, self._shown))
        while self._history[0][0] < now - 1:
            self._history.popleft()

    def _pixels(self):
        return clamp_to_screens((int(round(self._shown[0])), int(round(self._shown[1]))), self.screens)


def _gap(screen, point):
    x, y = screen.nearest(*point)
    return (x - point[0]) ** 2 + (y - point[1]) ** 2
