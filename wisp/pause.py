"""Notices a fist that is held for a moment and then opened, which pauses and resumes Wisp.

Opening the hand is what counts, because a hand at rest also makes a fist. In the
recordings that one lasted 4 seconds, and passing ones less than 1.
"""

import numpy as np

STILL = 0.4  # hand sizes a held fist may drift
FLICKER_S = 0.12  # a fist seen this recently still counts
REST_S = 3.0  # held longer than this, it is a hand at rest


class FistHold:
    def __init__(self, settings):
        self.settings = settings
        self._since = self._seen_at = self._palm = None

    @property
    def is_ready(self):
        """Opening the hand now would count."""
        if self._since is None:
            return False
        return self.settings.pause_ms / 1000 <= self._seen_at - self._since <= REST_S

    def update(self, now, f):
        """True once, when a fist opens after the right time. `f` is None without a hand."""
        if f is not None and f.is_fist:
            if self._since is None or np.linalg.norm(f.palm - self._palm) > STILL * f.scale:
                self._since, self._palm = now, f.palm
            self._seen_at = now
            return False
        if self._since is None or now - self._seen_at <= FLICKER_S:
            return False
        opened = self.is_ready and f is not None  # a hand that left the picture did not open
        self._since = None
        return opened
