"""Decides what the hand is doing. Pure logic: no camera, clock or Windows calls."""

from enum import Enum

import numpy as np


class State(Enum):
    NO_HAND = "no hand"
    ARMING = "getting ready"
    HOVER = "ready"
    PRESSED = "pinched"
    MOVE = "moving"
    LOST = "hand lost"


class GestureMachine:
    def __init__(self, settings):
        self.settings = settings
        self.state = State.NO_HAND
        self._since = 0.0  # when the current state began
        self._before_lost = State.NO_HAND
        self._pressed_at = None
        self._must_open = True  # ignore pinches until the hand has been open
        self._open_since = None

    def update(self, now, features, side):
        """The state after one tracking result. `features` is None without a hand."""
        if features is None:
            self._without_hand(now)
        else:
            self._with_hand(now, features, side)
        return self.state

    def _without_hand(self, now):
        if self.state is State.NO_HAND:
            return
        if self.state is not State.LOST:
            self._before_lost = self.state
            self._enter(State.LOST, now)
        if self._elapsed_ms(now) >= self.settings.lost_grace_ms:
            self._enter(State.NO_HAND, now)

    def _with_hand(self, now, features, side):
        if self.state is State.LOST:
            if self._elapsed_ms(now) < self.settings.lost_grace_ms:
                self.state = self._before_lost
            else:
                self._enter(State.NO_HAND, now)

        if self.state is State.NO_HAND:
            if self._is_wanted(side):
                self._must_open, self._open_since = True, None
                self._enter(State.ARMING, now)
        if self.state is State.ARMING:
            # Labels can flicker, so the side only matters until the hand is accepted.
            if not self._is_wanted(side):
                self._enter(State.NO_HAND, now)
                return
            self._watch_for_open(now, features)
            if self._must_open or self._elapsed_ms(now) < self.settings.arm_ms:
                return
            # A pinch made while getting ready counts now, so nobody has to wait for it.
            self._enter(State.HOVER, now)
        if self.state is State.NO_HAND:
            return
        if self.state is State.HOVER:
            self._hover(now, features)
        elif features.pinch > self.settings.pinch_open:
            self._enter(State.HOVER, now)
        elif self.state is State.PRESSED:
            moved = np.linalg.norm(features.palm - self._pressed_at) / features.scale
            if moved > self.settings.tap_move_max or self._elapsed_ms(now) > self.settings.tap_max_ms:
                self._enter(State.MOVE, now)

    def let_go(self, now):
        """Drop the current pinch. The hand must open before it can pinch again."""
        self._must_open = True
        self._enter(State.HOVER, now)

    def _watch_for_open(self, now, features):
        """A hand sliding into view can look open for one frame, so ask for a little longer."""
        if features.pinch <= self.settings.pinch_open or features.index_curled:
            self._open_since = None
            return
        if self._open_since is None:
            self._open_since = now
        if (now - self._open_since) * 1000 >= self.settings.open_ms:
            self._must_open = False

    def _hover(self, now, features):
        if features.pinch > self.settings.pinch_open:
            self._must_open = False
        if features.index_curled:
            # A fist puts the thumb on the index finger. Opening it is not a pinch either.
            self._must_open = True
        elif features.pinch < self.settings.pinch_close and not self._must_open:
            self._pressed_at = features.palm
            self._enter(State.PRESSED, now)

    def _is_wanted(self, side):
        return self.settings.hand in ("either", (side or "").lower())

    def _enter(self, state, now):
        self.state, self._since = state, now

    def _elapsed_ms(self, now):
        return (now - self._since) * 1000
