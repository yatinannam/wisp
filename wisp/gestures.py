"""Decides what the hand is doing. Pure logic: no camera, clock or Windows calls.

    thumb and index   tap: click         move: move the pointer
    thumb and middle  tap: right-click   move: drag

docs/GESTURES.md describes the states and where the numbers come from.
"""

from enum import Enum

import numpy as np

from wisp.pinch import Pinch, _ms


class State(Enum):
    NO_HAND = "no hand"
    ARMING = "getting ready"
    HOVER = "ready"
    PRESSED = "pinched"
    MOVE = "moving"
    MIDDLE_PRESSED = "middle finger pinched"
    DRAG = "dragging"
    LOST = "hand lost"


class Action(Enum):
    CLICK = "click"
    RIGHT_CLICK = "right-click"
    LEFT_DOWN = "left down"
    LEFT_UP = "left up"


PINCHING = (State.PRESSED, State.MOVE, State.MIDDLE_PRESSED, State.DRAG)
FOLLOWING = (State.MOVE, State.DRAG)  # the pointer follows the hand
WITH_MIDDLE_FINGER = (State.MIDDLE_PRESSED, State.DRAG)


class GestureMachine:
    def __init__(self, settings):
        self._settings = settings
        self.state = State.NO_HAND
        self._since = 0.0  # when the current state began
        self._actions = []
        self._button_is_down = False
        self._index, self._middle = Pinch(settings), Pinch(settings)
        self._last_pinch = self._index

        self._appeared_at = 0.0
        self._pressed_at = None  # palm position when the pinch closed
        self._can_be_tap = False
        self._tap_move_max = settings.tap_move_max
        self._move_ended_at = -1.0
        self._middle_is_waiting = False  # closed, but the index finger is just as close
        self._lost_at = 0.0
        self._before_lost = State.NO_HAND

    @property
    def settings(self):
        return self._settings

    @settings.setter
    def settings(self, settings):
        self._settings = self._index.settings = self._middle.settings = settings

    @property
    def is_opening(self):
        return self._active_pinch.is_opening

    @property
    def opened_at(self):
        return self._last_pinch.opened_at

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
        """Drop whatever the hand is doing. The fingers must open before they can pinch again."""
        self._index.forget()
        self._middle.forget()
        self._enter(State.HOVER, now)

    # Hand missing

    def _without_hand(self, now):
        if self.state is State.NO_HAND:
            return
        if self.state is not State.LOST:
            self._before_lost, self._lost_at = self.state, now
            self._can_be_tap = False
            self.state = State.LOST
        if _ms(now - self._lost_at) >= self._settings.lost_grace_ms:
            self._enter(State.NO_HAND, now)

    # Hand visible

    def _with_hand(self, now, f, side):
        if self.state is State.LOST:
            if _ms(now - self._lost_at) < self._settings.lost_grace_ms:
                self.state = self._before_lost
            else:
                self._enter(State.NO_HAND, now)
        if self.state is State.NO_HAND:
            if not self._is_wanted(side):
                return
            self._index, self._middle = Pinch(self._settings), Pinch(self._settings)
            self._appeared_at = now
            self._enter(State.ARMING, now)

        self._watch_fingers(now, f)
        if self.state is State.ARMING:
            self._arming(now, f, side)
        elif self.state is State.HOVER:
            self._hover(now, f)
        elif self.state in FOLLOWING:
            if not self._active_pinch.closed:
                self._move_ended_at = now
                self._enter(State.HOVER, now)
        else:
            self._pressed(now, f)

    def _watch_fingers(self, now, f):
        if f.index_curled:
            # A fist puts the thumb on the index finger. That is not a pinch, and neither is opening it.
            if self.state not in PINCHING:
                self._index.forget()
                self._middle.forget()
                return
        s = self._settings
        self._index.update(now, f.pinch, s.move_release_ms if self.state is State.MOVE else None)
        if f.middle_curled and self.state not in WITH_MIDDLE_FINGER:
            self._middle.forget()  # pointing, with the thumb resting on the folded finger
        else:
            self._middle.update(now, f.middle_pinch, s.drag_release_ms if self.state is State.DRAG else None)

    def _arming(self, now, f, side):
        # Labels can flicker, so the side only matters until the hand is accepted.
        if not self._is_wanted(side):
            self._enter(State.NO_HAND, now)
        elif self._index.known and _ms(now - self._appeared_at) >= self._settings.arm_ms:
            self._enter(State.HOVER, now)
            if self._index.closed:
                # Pinched while getting ready. Count it now, so nobody has to wait for Wisp.
                self._press(State.PRESSED, now, f)

    def _hover(self, now, f):
        self._middle_is_waiting = self._middle.just_closed or (self._middle_is_waiting and self._middle.closed)
        if self._index.just_closed:
            self._press(State.PRESSED, now, f)
        elif self._middle_is_waiting and not self._index.closed:
            if f.pinch > f.middle_pinch + self._settings.right_margin:
                self._press(State.MIDDLE_PRESSED, now, f)

    def _pressed(self, now, f):
        """A pinch that has not moved yet. It can become a tap, a move or a drag."""
        with_middle = self.state is State.MIDDLE_PRESSED
        pinch = self._active_pinch
        self._can_be_tap &= f.fingers_in_view
        if with_middle and self._index.just_closed:
            self.state = State.PRESSED  # the index finger joined in, so it is an index pinch
        elif not pinch.closed:
            duration = _ms((pinch.opened_at or now) - self._since)
            s = self._settings
            if self._can_be_tap and s.tap_min_ms <= duration <= s.tap_max_ms and not self._has_moved(f):
                self._actions.append(Action.RIGHT_CLICK if with_middle else Action.CLICK)
            self._enter(State.HOVER, now)
        elif not pinch.is_opening and self._has_moved(f):
            self._enter(State.DRAG if with_middle else State.MOVE, now)
        elif with_middle and self._elapsed(now) > self._settings.tap_max_ms:
            self._enter(State.DRAG, now)  # press and hold

    # Helpers

    @property
    def _active_pinch(self):
        return self._middle if self.state in WITH_MIDDLE_FINGER else self._index

    def _press(self, state, now, f):
        s = self._settings
        self._pressed_at = f.palm
        self._middle_is_waiting = False
        regrip = state is State.PRESSED and _ms(now - self._move_ended_at) < s.regrip_ms
        self._tap_move_max = s.regrip_move_max if regrip else s.tap_move_max
        # Arriving and leaving hands make false pinches, so be strict about clicks.
        seen_long_enough = _ms(now - self._appeared_at) >= s.click_after_ms
        self._can_be_tap = seen_long_enough and f.fingers_in_view
        self._enter(state, now)
        self._last_pinch = self._active_pinch

    def _has_moved(self, f):
        return np.linalg.norm(f.palm - self._pressed_at) / f.scale > self._tap_move_max

    def _is_wanted(self, side):
        return self._settings.hand in ("either", (side or "").lower())

    def _enter(self, state, now):
        """Change state. The button is down during a drag and at no other time."""
        if (state is State.DRAG) != self._button_is_down:
            self._button_is_down = state is State.DRAG
            self._actions.append(Action.LEFT_DOWN if self._button_is_down else Action.LEFT_UP)
        self.state, self._since = state, now

    def _elapsed(self, now):
        return _ms(now - self._since)
