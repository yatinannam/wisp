"""Turns hand movement into pointer positions, like a trackpad does."""

from collections import deque
from dataclasses import dataclass

import numpy as np

from wisp.filters import OneEuroFilter

SETTLED = 0.006  # screen heights moved in 0.1 s that still count as resting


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
        self._scale = None
        self._speed = 0.0  # hand sizes per second, smoothed
        self._target = self._shown = np.array(at, float)
        self._unit = min(self.screens, key=lambda screen: _gap(screen, at)).height
        self._history = deque([(now, self._shown)])

    def move(self, now, anchor, scale):
        """The new pointer position for a hand at `anchor`, `scale` frame heights in size."""
        moved = self._hand_movement(now, anchor, scale)
        if moved is not None:
            wanted = self._target + moved * self._gain(self._speed) * self._unit
            self._target = np.array(clamp_to_screens(wanted, self.screens), float)
            self._follow_target()
            # The rope would stop just short of an edge, so touch it when pushed against it.
            self._shown = np.where(self._target != wanted, self._target, self._shown)
            self._remember(now)
        return self._pixels()

    def wait(self, now, anchor, scale):
        """Keep track of the hand without moving the pointer."""
        self._hand_movement(now, anchor, scale)
        # Start smoothing afresh, or it would catch up with this movement later.
        self._filter = OneEuroFilter(self.settings.min_cutoff, self.settings.beta)
        self._hand = self._filter(now, anchor)
        self._remember(now)

    def end(self, now, opened_at=None):
        """The final position.

        Opening the fingers nudges the hand. If the pointer had settled before they
        began to open, go back to where it was then. If it was still on its way,
        or went far, the movement was meant.
        """
        cut = now - self.settings.rewind_ms / 1000
        if opened_at is not None:
            cut = min(cut, opened_at)
        earlier = self._shown_at(cut)
        if self.has_settled(cut) and np.linalg.norm(self._shown - earlier) <= self.settings.rewind_max * self._unit:
            self._shown = earlier
        return self._pixels()

    def has_settled(self, time):
        """Whether the pointer was resting just before `time`."""
        return np.linalg.norm(self._shown_at(time) - self._shown_at(time - 0.1)) <= SETTLED * self._unit

    def _shown_at(self, time):
        return next((p for t, p in reversed(self._history) if t <= time), self._history[0][1])

    def _hand_movement(self, now, anchor, scale):
        """Smoothed movement since the last call, in hand sizes."""
        hand, step = self._filter(now, anchor), now - self._time
        if step <= 0:
            return None
        # Turning the hand changes its apparent size. Follow that slowly, so it does not move the pointer.
        self._scale = scale if self._scale is None else self._scale + 0.1 * (scale - self._scale)
        moved = (hand - self._hand) / self._scale
        speed = float(np.linalg.norm(moved)) / step
        self._speed += step / (step + self.settings.speed_smoothing_ms / 1000) * (speed - self._speed)
        self._hand, self._time = hand, now
        return moved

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
