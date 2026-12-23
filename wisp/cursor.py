"""Turns hand movement into pointer positions, like a trackpad does."""

from collections import deque
from dataclasses import dataclass

import numpy as np

from wisp.filters import OneEuroFilter

TYPICAL_SIZE = 0.25  # of a hand, in frame heights, where `beta` was tuned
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


class HandMotion:
    """Smoothed movement of one point on the hand, in hand sizes."""

    def __init__(self, settings, now, anchor):
        self.settings = settings
        self._time = now
        self._scale = None
        self._speed = 0.0  # hand sizes per second, smoothed
        self._heading = np.zeros(2)  # mostly the last few movements
        self.restart(now, anchor)

    def restart(self, now, anchor):
        """Start smoothing afresh, so nothing catches up with earlier movement."""
        self._filter = OneEuroFilter(self.settings.min_cutoff, self.settings.beta)
        self._hand = self._filter(now, anchor)

    def moved(self, now, anchor, scale, onwards=False):
        """Movement since the last call, or None if no time has passed.

        With `onwards` it cannot turn back. Hands often start back while the fingers still open.
        """
        step = now - self._time
        if step <= 0:
            return None
        # Turning the hand changes its apparent size. Follow that slowly, so it does not count as movement.
        self._scale = scale if self._scale is None else self._scale + 0.1 * (scale - self._scale)
        # A distant hand moves less in the picture. Without this, the filter would take it for a slow one and lag.
        self._filter.beta = self.settings.beta * TYPICAL_SIZE / self._scale
        hand = self._filter(now, anchor)
        moved = (hand - self._hand) / self._scale
        speed = float(np.linalg.norm(moved)) / step
        self._speed += step / (step + self.settings.speed_smoothing_ms / 1000) * (speed - self._speed)
        self._hand, self._time = hand, now
        if onwards and moved @ self._heading < 0:
            return np.zeros(2)
        self._heading = 0.8 * self._heading + moved
        return moved

    def gain(self, slow, fast):
        """Somewhere between the two, depending on how fast the hand moves."""
        return slow + (fast - slow) * self.share_of_fast(self.settings.slow_below, self.settings.fast_above)

    def share_of_fast(self, slow_below, fast_above):
        """0 for a slow hand, 1 for a fast one."""
        return min(max((self._speed - slow_below) / (fast_above - slow_below), 0), 1)


class CursorMover:
    """Follows the hand from begin() to end(). Positions are in screen pixels."""

    def __init__(self, settings, screens):
        """`screens` is a list, or a function that returns the current ones."""
        self.settings = settings
        self._find_screens = screens if callable(screens) else lambda: screens
        self.screens = self._find_screens()

    def begin(self, now, anchor, at):
        # Screens come and go. For a moment there can be none, and then the last ones have to do.
        self.screens = self._find_screens() or self.screens
        self._motion = HandMotion(self.settings, now, anchor)
        self._target = self._shown = np.array(at, float)
        self._unit = min(self.screens, key=lambda screen: _gap(screen, at)).height
        self._history = deque([(now, self._shown)])

    def move(self, now, anchor, scale, onwards=False):
        """The new pointer position for a hand at `anchor`, `scale` frame heights in size."""
        self._motion.settings = s = self.settings
        moved = self._motion.moved(now, anchor, scale, onwards)
        if moved is not None:
            wanted = self._target + moved * s.speed * self._motion.gain(s.slow_gain, s.fast_gain) * self._unit
            self._target = np.array(clamp_to_screens(wanted, self.screens), float)
            self._follow_target()
            # The rope would stop just short of an edge, so touch it when pushed against it.
            self._shown = np.where(self._target != wanted, self._target, self._shown)
            self._remember(now)
        return self._pixels()

    def wait(self, now, anchor, scale):
        """Keep track of the hand without moving the pointer."""
        self._motion.moved(now, anchor, scale)
        self._motion.restart(now, anchor)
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
