"""Pointing with the index finger: the pointer goes where the finger goes, and a pinch is only the button.

Point with only the index finger straight. Any other pose leaves the pointer alone, so
a hand can come back to a better place, like lifting a mouse. Pinch to click, or pinch
and move to drag. docs/GESTURES.md has the details, and D74 the reasons.
"""

import numpy as np

from wisp.cursor import CursorMover, clamp_to_screens

POSE_S = 0.1  # the pose must be there, or gone, for this long
HOLD_S = 0.15  # opening the fingers moves the hand, so the pointer waits this long after a pinch
CATCH_UP = 0.3  # of a fast movement can go into closing the gap that slow movement left
WIDEST_GAP = 0.2  # screen heights
FURTHEST_BACK = 0.1  # screen heights


class PointingPose:
    """Whether the hand points, without the flicker of single frames."""

    def __init__(self):
        self.is_on = False
        self._since = None

    @property
    def is_ending(self):
        """The pose looks different now, but it is too early to be sure. Changing it moves the finger too."""
        return self.is_on and self._since is not None

    def update(self, now, is_pointing):
        if is_pointing == self.is_on:
            self._since = None
        elif self._since is None:
            self._since = now
        elif now - self._since >= POSE_S - 1e-6:
            self.is_on, self._since = is_pointing, None
        return self.is_on


class FingerMover(CursorMover):
    """The same place of the finger is the same place on the screen, for as long as it points.

    Slow movement is more precise and falls behind that. Fast movement catches up again.
    """

    def begin(self, now, anchor, at):
        super().begin(now, anchor, at)
        self._gap = np.zeros(2)  # screen heights from the pointer to where the finger really points

    def move(self, now, anchor, scale, onwards=False):
        self._motion.settings = s = self.settings
        moved = self._motion.moved(now, anchor, scale, onwards)
        if moved is None:
            return self._pixels()
        full = moved * s.finger_fast * s.finger_speed
        share = self._motion.share_of_fast(s.finger_slow_below, s.finger_fast_above)
        step = full * (s.finger_slow / s.finger_fast + (1 - s.finger_slow / s.finger_fast) * share)
        self._gap = self._gap + full - step
        size = float(np.linalg.norm(self._gap))
        if size > 0:
            back = self._gap * min(1, CATCH_UP * share * float(np.linalg.norm(full)) / size)
            step, self._gap = step + back, self._gap - back
            # A longer way behind would never be made up. The finger then simply points a little differently.
            self._gap = self._gap * min(1, WIDEST_GAP / max(size, 1e-9))
        wanted = self._target + step * self._unit
        self._target = np.array(clamp_to_screens(wanted, self.screens), float)
        at_edge = self._target != wanted
        self._gap = np.where(at_edge, 0, self._gap)  # pushing past an edge moves the whole area along
        self._follow_target()
        self._shown = np.where(at_edge, self._target, self._shown)
        self._remember(now)
        return self._pixels()

    def go_back(self, now, seconds):
        """Return to where the pointer was before the fingers began to close, and stay there."""
        back = self._shown_at(now - seconds) - self._shown
        limit = FURTHEST_BACK * self._unit  # a pinch in the middle of a fast movement was not aimed at all
        self._shown = self._shown + back * min(1, limit / max(float(np.linalg.norm(back)), 1e-9))
        self._stay()
        self._remember(now)
        return self._pixels()

    def end(self, now, opened_at=None):
        point = super().end(now, opened_at)
        self._stay()
        return point

    def _stay(self):
        """Forget what the opening or closing fingers added, or the next movement would begin with a jump."""
        self._target, self._gap = self._shown.copy(), np.zeros(2)
