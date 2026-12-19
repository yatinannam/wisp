"""Decides what the hand is doing. Pure logic: no camera, clock or Windows calls.

docs/GESTURES.md describes the states and where the numbers come from.
"""

from enum import Enum

import numpy as np


class State(Enum):
    NO_HAND = "no hand"
    ARMING = "getting ready"
    HOVER = "ready"
    PRESSED = "pinched"
    MOVE = "moving"
    TAP_PENDING = "tapped"
    SECOND_PRESS = "pinched again"
    DRAG = "dragging"
    RIGHT_PRESSED = "middle finger pinched"
    LOST = "hand lost"


class Action(Enum):
    CLICK = "click"
    DOUBLE_CLICK = "double-click"
    RIGHT_CLICK = "right-click"
    LEFT_DOWN = "left down"
    LEFT_UP = "left up"


PINCHING = (State.PRESSED, State.MOVE, State.SECOND_PRESS, State.DRAG, State.RIGHT_PRESSED)
FOLLOWING = (State.MOVE, State.DRAG)  # the pointer follows the hand


class GestureMachine:
    def __init__(self, settings):
        self.settings = settings
        self.state = State.NO_HAND
        self.opened_at = None  # when the fingers began to open, during and after a pinch
        self._since = 0.0  # when the current state began
        self._actions = []
        self._button_is_down = False
        self._owes_click = False  # a finished tap that may still become a double-click or drag

        self._appeared_at = 0.0
        self._open_since = None
        self._must_open = True  # ignore pinches until the hand has been open
        self._middle_ready = False  # the same for the middle finger

        self._pressed_at = None  # palm position when the pinch closed
        self._can_be_tap = False
        self._tightest = 1.0  # smallest finger gap in this pinch
        self._usual = 1.0  # typical finger gap in this pinch
        self._above_limit_since = None
        self._widest_since_tap = 0.0
        self._moved_until = -1.0

        self._lost_at = 0.0
        self._before_lost = State.NO_HAND

    @property
    def is_opening(self):
        """The fingers are coming apart, but it is too early to call it a release."""
        return self._above_limit_since is not None

    def update(self, now, features, side):
        """The state after one tracking result. `features` is None without a hand."""
        if features is None:
            self._without_hand(now)
        else:
            self._with_hand(now, features, side)
        return self.state

    def take_actions(self):
        """Mouse actions since the last call, in order."""
        actions, self._actions = self._actions, []
        return actions

    def let_go(self, now):
        """Drop whatever the hand is doing. It must open before it can pinch again."""
        self._must_open, self._middle_ready = True, False
        self._enter(State.HOVER, now)

    # Hand missing

    def _without_hand(self, now):
        if self.state is State.NO_HAND:
            return
        if self.state is State.TAP_PENDING:
            self._enter(State.HOVER, now)  # the tap was complete, so its click is too
        if self.state is not State.LOST:
            self._before_lost, self._lost_at = self.state, now
            self._can_be_tap = False
            self.state = State.LOST
        if _ms(now - self._lost_at) >= self.settings.lost_grace_ms:
            self._enter(State.NO_HAND, now)

    # Hand visible

    def _with_hand(self, now, f, side):
        if self.state is State.LOST:
            if _ms(now - self._lost_at) < self.settings.lost_grace_ms:
                self.state = self._before_lost
            else:
                self._enter(State.NO_HAND, now)

        if self.state is State.NO_HAND and self._is_wanted(side):
            self._must_open, self._middle_ready, self._open_since = True, False, None
            self._appeared_at = now
            self._enter(State.ARMING, now)
        if self.state is State.ARMING and not self._finish_arming(now, f, side):
            return

        if self.state is State.HOVER:
            self._hover(now, f)
        elif self.state is State.TAP_PENDING:
            self._tap_pending(now, f)
        elif self.state is State.RIGHT_PRESSED:
            self._right_pressed(now, f)
        elif self.state in FOLLOWING:
            self._following(now, f)
        elif self.state in PINCHING:
            self._pressed(now, f)

    def _finish_arming(self, now, f, side):
        # Labels can flicker, so the side only matters until the hand is accepted.
        if not self._is_wanted(side):
            self._enter(State.NO_HAND, now)
            return False
        # A hand sliding into view can look open for one frame, so ask for a little longer.
        if f.pinch <= self.settings.pinch_open or f.index_curled:
            self._open_since = None
        elif self._open_since is None:
            self._open_since = now
        if self._open_since is not None and _ms(now - self._open_since) >= self.settings.open_ms:
            self._must_open = False
        if self._must_open or self._elapsed(now) < self.settings.arm_ms:
            return False
        # A pinch made while getting ready counts now, so nobody has to wait for it.
        self._enter(State.HOVER, now)
        return True

    def _hover(self, now, f):
        self._notice_open_fingers(f)
        if f.index_curled:
            # A fist puts the thumb on the index finger. Opening it is not a pinch either.
            self._must_open, self._middle_ready = True, False
        elif self._is_right_pinch(f):
            self._press(State.RIGHT_PRESSED, now, f, f.middle_pinch)
        elif f.pinch < self.settings.pinch_close and not self._must_open:
            self._press(State.PRESSED, now, f, f.pinch)

    def _pressed(self, now, f):
        """A pinch that has not moved yet. It can become a tap, a move or a drag."""
        s = self.settings
        self._can_be_tap &= f.fingers_in_view
        self._notice_open_fingers(f)
        second = self.state is State.SECOND_PRESS
        if self._is_released(now, f.pinch, patient=False):
            if self._was_tap(f) and second:
                self._owes_click = False
                self._actions.append(Action.DOUBLE_CLICK)
            elif self._was_tap(f):
                self._owes_click, self._widest_since_tap = True, f.pinch
                self._enter(State.TAP_PENDING, now)
                return
            self._enter(State.HOVER, now)
        elif not self.is_opening and self._has_moved(f):
            self._enter(State.DRAG if second else State.MOVE, now)
        elif second and self._elapsed(now) > s.tap_max_ms:
            self._enter(State.DRAG, now)  # tap, then press and hold

    def _following(self, now, f):
        self._notice_open_fingers(f)
        if self._is_released(now, f.pinch, patient=True):
            self._moved_until = now
            self._enter(State.HOVER, now)

    def _tap_pending(self, now, f):
        """After a tap. A second pinch soon enough makes it a double-click or a drag."""
        s = self.settings
        self._notice_open_fingers(f)
        self._widest_since_tap = max(self._widest_since_tap, f.pinch)
        # Between quick taps the fingers barely open, so then closing means getting nearly as tight again.
        opened_properly = self._widest_since_tap > s.pinch_open
        closed = s.pinch_close if opened_properly else min(s.pinch_close, self._tightest + s.tap_rise / 2)
        if self._elapsed(now) > s.second_pinch_ms or self._is_right_pinch(f):
            self._enter(State.HOVER, now)
            self._hover(now, f)
        elif f.pinch < closed and not f.index_curled:
            self._press(State.SECOND_PRESS, now, f, f.pinch)

    def _right_pressed(self, now, f):
        self._can_be_tap &= f.fingers_in_view
        if f.pinch < self.settings.pinch_close and f.pinch < f.middle_pinch + self.settings.right_margin:
            # The index finger joined in, so it is a left pinch.
            self.state, self._tightest, self._usual = State.PRESSED, f.pinch, f.pinch
            self._above_limit_since = None
        elif self._is_released(now, f.middle_pinch, patient=False):
            if self._was_tap(f):
                self._actions.append(Action.RIGHT_CLICK)
            self._enter(State.HOVER, now)
        elif self._has_moved(f):
            self._enter(State.HOVER, now)

    # Opening and closing

    def _press(self, state, now, f, gap):
        s = self.settings
        self._pressed_at = f.palm
        self._must_open, self._middle_ready = True, False
        self._tightest = self._usual = gap
        self._above_limit_since = self.opened_at = None
        # Arriving hands, leaving hands and the end of a move all make false pinches.
        self._can_be_tap = (
            f.fingers_in_view
            and _ms(now - self._appeared_at) >= s.click_after_ms
            and _ms(now - self._moved_until) >= s.settle_ms
        )
        self._enter(state, now)

    def _is_released(self, now, gap, patient):
        """Whether the pinch has ended.

        A loose pinch wobbles open for a frame or two while the hand moves, so be
        patient then. Quick taps only open the fingers slightly, so right after a
        tight and still pinch a small opening is enough.
        """
        s = self.settings
        self._tightest = min(self._tightest, gap)
        if gap <= self._usual + s.tap_rise:
            self._usual += 0.2 * (gap - self._usual)
            self.opened_at = None
        elif self.opened_at is None:
            self.opened_at = now

        limit = s.pinch_open
        if not patient and self._tightest < s.tight_pinch:
            limit = min(limit, self._tightest + s.tap_rise)
        if gap <= limit:
            self._above_limit_since = None
            return False
        if self._above_limit_since is None:
            self._above_limit_since = now
        waited = _ms(now - self._above_limit_since)
        if patient:
            return waited >= s.move_release_ms
        return gap > s.pinch_wide or waited >= s.tap_release_ms

    def _was_tap(self, f):
        duration = _ms(self._above_limit_since - self._since)
        s = self.settings
        return self._can_be_tap and s.tap_min_ms <= duration <= s.tap_max_ms and not self._has_moved(f)

    def _has_moved(self, f):
        return np.linalg.norm(f.palm - self._pressed_at) / f.scale > self.settings.tap_move_max

    def _notice_open_fingers(self, f):
        if f.pinch > self.settings.pinch_open:
            self._must_open = False
        if f.middle_pinch > self.settings.pinch_open:
            self._middle_ready = True

    def _is_right_pinch(self, f):
        s = self.settings
        return (
            self._middle_ready
            and f.middle_pinch < s.pinch_close
            and f.pinch > max(s.pinch_close, f.middle_pinch + s.right_margin)
            and not f.middle_curled
            and not f.index_curled
        )

    # Helpers

    def _is_wanted(self, side):
        return self.settings.hand in ("either", (side or "").lower())

    def _enter(self, state, now):
        """Change state. Only a drag holds the button, and only a second pinch delays a click."""
        if state is State.DRAG and not self._button_is_down:
            self._owes_click, self._button_is_down = False, True
            self._actions.append(Action.LEFT_DOWN)
        if self._button_is_down and state is not State.DRAG:
            self._button_is_down = False
            self._actions.append(Action.LEFT_UP)
        if self._owes_click and state not in (State.TAP_PENDING, State.SECOND_PRESS):
            self._owes_click = False
            self._actions.append(Action.CLICK)
        if state not in PINCHING:
            self._above_limit_since = None
        self.state, self._since = state, now

    def _elapsed(self, now):
        return _ms(now - self._since)


def _ms(seconds):
    return round(seconds * 1000, 3)  # rounding hides floating point dust at exact limits
