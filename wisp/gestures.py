"""Decides what the hand is doing. Pure logic: no camera, clock or Windows calls.

docs/GESTURES.md describes the states and why a click works the way it does.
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
    LEFT_DOWN = "left down"
    LEFT_UP = "left up"
    RIGHT_CLICK = "right click"


PINCHING = (State.PRESSED, State.MOVE, State.SECOND_PRESS, State.DRAG, State.RIGHT_PRESSED)
FOLLOWING = (State.MOVE, State.DRAG)  # the pointer follows the hand
# Entering any other state lets go of the left button.
MAY_HOLD_BUTTON = (State.TAP_PENDING, State.SECOND_PRESS, State.DRAG, State.LOST)


class GestureMachine:
    def __init__(self, settings):
        self.settings = settings
        self.state = State.NO_HAND
        self._since = 0.0  # when the current state began
        self._actions = []
        self._left_is_down = False

        self._appeared_at = 0.0
        self._open_since = None
        self._must_open = True  # ignore pinches until the hand has been open
        self._middle_ready = False  # the same for the middle finger

        self._pressed_at = None  # palm position when the pinch closed
        self._can_be_tap = False
        self._lost_at = 0.0
        self._before_lost = State.NO_HAND

    def update(self, now, features, side):
        """The state after one tracking result. `features` is None without a hand."""
        if features is None:
            self._without_hand(now)
        else:
            self._with_hand(now, features, side)
        return self.state

    def take_actions(self):
        """Button actions since the last call, in order."""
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
        elif self.state in PINCHING:
            self._pinched(now, f)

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
        elif f.pinch < self.settings.pinch_close and not self._must_open:
            self._press(State.PRESSED, now, f)
        elif self._is_right_pinch(f):
            self._press(State.RIGHT_PRESSED, now, f)

    def _tap_pending(self, now, f):
        self._notice_open_fingers(f)
        if self._elapsed(now) > self.settings.second_pinch_ms or self._is_right_pinch(f):
            self._enter(State.HOVER, now)
            self._hover(now, f)
        elif f.pinch < self.settings.pinch_close and not f.index_curled:
            self._press(State.SECOND_PRESS, now, f)

    def _pinched(self, now, f):
        self._can_be_tap &= f.fingers_in_view
        if f.pinch > self.settings.pinch_open:
            self._released(now, f)
        elif self.state in (State.PRESSED, State.SECOND_PRESS) and not self._is_brief_and_still(now, f):
            self._enter(State.MOVE if self.state is State.PRESSED else State.DRAG, now)

    def _released(self, now, f):
        tapped = self._can_be_tap and self._is_brief_and_still(now, f)
        if tapped and self.state is State.PRESSED:
            # Press now and let go later. See "How tap, double-click and drag are told apart".
            self._actions.append(Action.LEFT_DOWN)
            self._left_is_down = True
            self._enter(State.TAP_PENDING, now)
            return
        if tapped and self.state is State.SECOND_PRESS:
            self._actions += [Action.LEFT_UP, Action.LEFT_DOWN]
        self._enter(State.HOVER, now)

    def _right_pressed(self, now, f):
        self._can_be_tap &= f.fingers_in_view
        if f.pinch < self.settings.pinch_close and not f.index_curled:
            self.state = State.PRESSED  # the index finger joined in, so it is a left pinch
        elif f.middle_pinch > self.settings.pinch_open:
            if self._can_be_tap and self._is_brief_and_still(now, f):
                self._actions.append(Action.RIGHT_CLICK)
            self._enter(State.HOVER, now)
        elif not self._is_brief_and_still(now, f):
            self._enter(State.HOVER, now)

    # Helpers

    def _press(self, state, now, f):
        self._pressed_at = f.palm
        self._middle_ready = False
        # Entering and leaving hands make false pinches, so be strict about clicks.
        seen_long_enough = _ms(now - self._appeared_at) >= self.settings.click_after_ms
        self._can_be_tap = seen_long_enough and f.fingers_in_view
        self._enter(state, now)

    def _notice_open_fingers(self, f):
        if f.pinch > self.settings.pinch_open:
            self._must_open = False
        if f.middle_pinch > self.settings.pinch_open:
            self._middle_ready = True

    def _is_right_pinch(self, f):
        return (
            self._middle_ready
            and f.middle_pinch < self.settings.pinch_close
            and f.pinch > self.settings.pinch_open
            and not f.middle_curled
            and not f.index_curled
        )

    def _is_brief_and_still(self, now, f):
        moved = np.linalg.norm(f.palm - self._pressed_at) / f.scale
        return self._elapsed(now) <= self.settings.tap_max_ms and moved <= self.settings.tap_move_max

    def _is_wanted(self, side):
        return self.settings.hand in ("either", (side or "").lower())

    def _enter(self, state, now):
        if self._left_is_down and state not in MAY_HOLD_BUTTON:
            self._actions.append(Action.LEFT_UP)
            self._left_is_down = False
        self.state, self._since = state, now

    def _elapsed(self, now):
        return _ms(now - self._since)


def _ms(seconds):
    return round(seconds * 1000, 3)  # rounding hides floating point dust at exact limits
