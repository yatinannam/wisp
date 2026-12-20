"""Decides what the hand is doing. Pure logic: no camera, clock or Windows calls.

    thumb and index   tap: click         move: move the pointer   just after a tap, move: select
    thumb and middle  tap: right-click   move: scroll   hold, then move: drag

docs/GESTURES.md describes the states and where the numbers come from.
"""

from enum import Enum

import numpy as np

from wisp.features import INDEX_ABOVE
from wisp.pinch import Pinch, _ms


class State(Enum):
    NO_HAND = "no hand"
    ARMING = "getting ready"
    HOVER = "ready"
    PRESSED = "pinched"
    MOVE = "moving"
    DRAG = "dragging"
    SCROLL = "scrolling"
    LOST = "hand lost"
    PAUSED = "paused"  # used by the controller, for all hands at once


class Action(Enum):
    CLICK = "click"
    RIGHT_CLICK = "right-click"
    LEFT_DOWN = "left down"
    LEFT_UP = "left up"


PINCHING = (State.PRESSED, State.MOVE, State.DRAG, State.SCROLL)
FOLLOWING = (State.MOVE, State.DRAG)  # the pointer follows the hand
CLEAR = 0.8  # how one-sided the votes must be to decide at once
ENOUGH_VOTES = 6  # otherwise, frames to look at first
SETTLE_MS = 60  # closing the fingers moves them a little, so measure from here
WRONG_HAND_MS = 250  # labels flicker, mostly in quick waves, so a hand must be the wrong one for this long
FIST_MS = 100  # a pinch that is a fist for this long was never a pinch


class GestureMachine:
    def __init__(self, settings):
        self._settings = settings
        self.state = State.NO_HAND
        self._since = 0.0  # when the current state began
        self._actions = []
        self._button_is_down = False
        self._pinch = Pinch(settings)

        self._appeared_at = 0.0
        self._closed_at = self._settled_at = None  # where the pinch was, for either finger
        self._moved, self._moved_at = False, 0.0
        self._votes = []  # which finger it looks like, one per frame of this pinch
        self._other_finger_since = None
        self._can_be_tap = False
        self._tap_move_max = settings.tap_move_max
        self._move_ended_at = -1.0
        self._clicked_at = -10.0
        self._after_click = False  # this pinch closed just after a click
        self.uses_middle_finger = False  # for the move, drag or scroll going on
        self._lost_at = 0.0
        self._fist_since = None
        self._wrong_hand_since = None
        self._before_lost = State.NO_HAND

    @property
    def settings(self):
        return self._settings

    @settings.setter
    def settings(self, settings):
        self._settings = self._pinch.settings = settings

    @property
    def is_opening(self):
        return self._pinch.is_opening

    @property
    def opened_at(self):
        return self._pinch.opened_at

    def will_drag(self, now):
        """Moving now would drag: after a tap, or because the middle finger was held long enough."""
        if self.state is not State.PRESSED:
            return False
        return self.held_long_enough(now) or (self._after_click and not self._is_middle_finger())

    def held_long_enough(self, now):
        """The middle finger has been pinched and still for long enough to drag."""
        if self.state is not State.PRESSED or not self._is_middle_finger():
            return False
        return self._elapsed(now) >= self._settings.drag_hold_ms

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
        self._pinch.forget()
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
            self._pinch = Pinch(self._settings)
            self._appeared_at = now
            self._enter(State.ARMING, now)

        if self._is_wrong_hand(now, side):
            self._enter(State.NO_HAND, now)
            return

        self._watch_fingers(now, f)
        self._watch_fist(now, f)
        if self.state is State.ARMING:
            self._arming(now, f, side)
        elif self.state is State.HOVER:
            if self._pinch.just_closed:
                self._press(now, f)
        elif self.state is State.PRESSED:
            if self._fist_since is not None and _ms(now - self._fist_since) >= FIST_MS:
                self.let_go(now)
            else:
                self._pressed(now, f)
        elif not self._pinch.closed:
            self._move_ended_at = now
            self._enter(State.HOVER, now)
        elif self._has_changed_fingers(now, f):
            self._enter(State.HOVER, now)
            self._press(now, f)

    def _watch_fingers(self, now, f):
        """Follow one gap, to whichever finger is closer. Which finger it is gets decided separately."""
        s = self._settings
        pinching = self.state in PINCHING
        if f.index_curled and not pinching:
            # A fist puts the thumb on the index finger. That is not a pinch, and neither is opening it.
            self._pinch.forget()
            return
        pointing = f.middle_curled and not pinching  # the thumb may rest on the folded middle finger
        gap = f.pinch if pointing else min(f.pinch, f.middle_pinch)
        release_ms = {
            State.MOVE: s.move_release_ms,
            State.SCROLL: s.move_release_ms,
            State.DRAG: s.drag_release_ms,
        }.get(self.state)
        self._pinch.update(now, gap, release_ms)

    def _watch_fist(self, now, f):
        if not f.is_fist:
            self._fist_since = None
        elif self._fist_since is None:
            self._fist_since = now

    def _arming(self, now, f, side):
        # Labels can flicker, so the side only matters until the hand is accepted.
        if not self._is_wanted(side):
            self._enter(State.NO_HAND, now)
        elif self._pinch.known and _ms(now - self._appeared_at) >= self._settings.arm_ms:
            self._enter(State.HOVER, now)
            if self._pinch.closed:
                # Pinched while getting ready. Count it now, so nobody has to wait for Wisp.
                self._press(now, f)

    def _press(self, now, f):
        s = self._settings
        self._votes = [f.which]
        self._closed_at, self._settled_at, self._moved = _grips(f), None, False
        self._other_finger_since = None
        regrip = _ms(now - self._move_ended_at) < s.regrip_ms
        self._tap_move_max = s.regrip_move_max if regrip else s.tap_move_max
        self._after_click = _ms(now - self._clicked_at) < s.select_ms
        if regrip:
            self._settled_at = self._closed_at
        # Arriving and leaving hands make false pinches, so be strict about clicks.
        seen_long_enough = _ms(now - self._appeared_at) >= s.click_after_ms
        self._can_be_tap = seen_long_enough and f.fingers_in_view
        self._enter(State.PRESSED, now)

    def _pressed(self, now, f):
        """A pinch that has not moved yet. It can become a tap, a move or a drag."""
        s = self._settings
        self._can_be_tap &= f.fingers_in_view
        if not self._pinch.closed:
            duration = _ms((self._pinch.opened_at or now) - self._since)
            closed_to_fist = self._fist_since is not None and _ms(now - self._fist_since) >= s.tap_release_ms
            if self._can_be_tap and not closed_to_fist and s.tap_min_ms <= duration <= s.tap_max_ms and not self._moved:
                if self._is_middle_finger():
                    self._actions.append(Action.RIGHT_CLICK)
                else:
                    self._actions.append(Action.CLICK)
                    self._clicked_at = self._pinch.opened_at or now
            self._enter(State.HOVER, now)
            return
        if self._pinch.is_opening or self._pinch.opened_at is not None:
            return  # opening the fingers moves them too
        self._votes.append(f.which)
        if self._settled_at is None and self._elapsed(now) >= SETTLE_MS:
            self._settled_at = _grips(f)
        if not self._moved and self._has_moved(f):
            self._moved, self._moved_at = True, now
        # From here the finger is settled, so a hand that turns cannot switch between moving and dragging.
        decided = len(self._votes) >= ENOUGH_VOTES or abs(np.median(self._votes)) >= CLEAR
        if self._moved and decided:
            self.uses_middle_finger = self._is_middle_finger()
            if not self.uses_middle_finger:
                self._enter(State.DRAG if self._after_click else State.MOVE, now)
            else:
                held_first = _ms(self._moved_at - self._since) >= s.drag_hold_ms
                self._enter(State.DRAG if held_first else State.SCROLL, now)
        elif self._is_middle_finger() and self._elapsed(now) > s.tap_max_ms:
            self.uses_middle_finger = True
            self._enter(State.DRAG, now)  # press and hold

    # Helpers

    def _is_middle_finger(self):
        """Judge the whole pinch. Seen from the side, single frames often show the wrong finger closer."""
        return np.median(self._votes) < INDEX_ABOVE

    def _has_changed_fingers(self, now, f):
        """The thumb slid to the other finger without opening. The first finger is then well away from it."""
        own_gap = f.middle_pinch if self.uses_middle_finger else f.pinch
        if own_gap <= self._settings.finger_away:
            self._other_finger_since = None
        elif self._other_finger_since is None:
            self._other_finger_since = now
        since = self._other_finger_since
        return since is not None and _ms(now - since) >= self._settings.drag_release_ms

    def _has_moved(self, f):
        finger = 1 if self._is_middle_finger() else 0

        def travelled(start):
            return np.linalg.norm(_grips(f)[finger] - start[finger]) / f.scale

        if self._settled_at is not None and travelled(self._settled_at) > self._tap_move_max:
            return True
        return travelled(self._closed_at) > self._settings.tap_drift_max

    def _is_wrong_hand(self, now, side):
        """The choice of hand can change while one is in view, or the other hand can take its place."""
        if self._is_wanted(side):
            self._wrong_hand_since = None
        elif self._wrong_hand_since is None:
            self._wrong_hand_since = now
        since = self._wrong_hand_since
        return since is not None and _ms(now - since) >= WRONG_HAND_MS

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


def _grips(f):
    return f.index_grip, f.middle_grip
