"""Connects tracking results to the mouse."""

import threading
import time
from collections import deque
from dataclasses import replace

import numpy as np

from wisp import log
from wisp.config import Settings
from wisp.cursor import CursorMover
from wisp.features import measure
from wisp.gestures import Action, FOLLOWING, GestureMachine, Look, PINCHING, State
from wisp.hand_wave import RETURN_S, WaveDetector
from wisp.pause import FistHold
from wisp.pointing import HOLD_S, FingerMover, PointingPose
from wisp.recorder import LastSeconds
from wisp.scroll import Scroller, Stroke

GLIDE_STEPS = 3
SAME_HAND_WITHIN = 1.5  # hand sizes a hand can move between two results
FASTEST = 10.0  # hand sizes per second, so a hand that was out of sight can be further away
DUPLICATE_WITHIN = 0.5  # closer than this, two hands are one hand found twice
READINESS = (State.NO_HAND, State.ARMING, State.LOST, State.HOVER)
MOST_ERRORS, ERRORS_WITHIN_S = 5, 10.0  # after more than this, control stops
OWN_PIXELS = 2  # a pointer further from where Wisp put it was moved by the real mouse
CLICK_SHOWN_S = 0.15  # by the dot
STALLED_AFTER_S = 0.5  # no results for this long means tracking has stopped


class DryMouse:
    """Remembers what would have happened, without touching the real mouse."""

    def __init__(self, at=(0, 0)):
        self._at = at
        self.left_is_down = False
        self.events = []

    def position(self):
        return self._at

    def move_to(self, x, y):
        self._at = (x, y)
        self.events.append("move")

    def left_down(self):
        self.left_is_down = True
        self.events.append("left down")

    def start_drag(self):
        self.left_down()

    def left_up(self):
        self.left_is_down = False
        self.events.append("left up")

    def click(self):
        self.events.append("click")

    def right_click(self):
        self.events.append("right-click")

    def scroll(self, across, up):
        self.events.append(("scroll", across, up))

    def switch_desktop(self, forward):
        self.events.append("next desktop" if forward else "previous desktop")

    def release_all(self):
        if self.left_is_down:
            self.left_up()


class _Follower:
    """One visible hand and what it is doing."""

    def __init__(self, settings):
        self.machine = GestureMachine(settings)
        self.wave = WaveDetector(settings)
        self.fist = FistHold(settings)
        self.pose = PointingPose()
        self.opened_fist = False  # for one result only
        self.features = None
        self.waved = None  # "left" or "right", for one result only
        self.seen_at = 0.0

    def update(self, now, features, side):
        self.features = features or self.features
        state = self.machine.update(now, features, side)
        if features is not None:
            self.seen_at = now
            if state not in PINCHING:  # a pinch changes the pose
                self.pose.update(now, features.is_pointing)
        self.waved = self.wave.update(now, features, pinched=state in PINCHING)
        usable = features if state is not State.NO_HAND and state not in FOLLOWING else None
        self.opened_fist = self.fist.update(now, usable)

    def apply(self, settings):
        self.machine.settings = self.wave.settings = self.fist.settings = settings


class Controller:
    """Takes one tracking result at a time and works the mouse to match.

    Either hand can be used. The first to pinch has control until it lets go.
    """

    def __init__(self, settings, mouse, screens, model=None, scroller=None, recent=None):
        self._mouse = mouse
        self.model = model  # a trained HandModel, if there is one
        self._mover = CursorMover(settings, screens)
        self._glider = Glider(mouse, settings.glide_ms)
        self._scroller = scroller or Scroller(mouse, settings)
        self._stroke = None  # the scrolling movement going on, if any
        self._caught_page = False  # the current pinch stopped a gliding page
        self._followers = []
        self._active = None  # the follower that has control
        self._moving = False
        self._finger = FingerMover(settings, screens)
        self._pointed = State.HOVER  # what the pointing hand did in the last result
        self._hold_until = 0.0
        self._sent = None  # where the pointing finger last put the pointer
        self._followed = self._last_points = None
        self._clicked_at = -10.0
        self._confirmed = None, -10.0  # the last click, for the dot, and when by the clock
        self._switched_to = None  # what the last wave did
        self._last_wave = None  # time, 1 for right or -1 for left. Outlives the hand that made it.
        self.recent = recent or LastSeconds()
        self._error = None
        self._errors_at = deque(maxlen=MOST_ERRORS)
        self._stopped = False
        self.ignored_side = None  # "left" or "right" while only a hand that is switched off can be seen
        self._now = 0.0  # time of the latest result
        self._lock = threading.RLock()
        self._last_result_at = time.monotonic()
        self._watchdog = None
        self._watchdog_stop = threading.Event()
        self.last_action = None
        self.paused = False
        self.settings = settings

    @property
    def state(self):
        with self._lock:
            if self.paused:
                return State.PAUSED
            if self._active:
                state = self._active.machine.state
                return State.MOVE if state is State.HOVER and self._moving else state  # only pointing does this
            states = [f.machine.state for f in self._followers]
            return max(states, key=READINESS.index, default=State.NO_HAND)

    @property
    def error(self):
        """Why control stopped for good, or None."""
        return self._error

    @property
    def look(self):
        """What the dot by the pointer shows: a State or a Look."""
        with self._lock:
            state, active = self.state, self._active
            click, at = self._confirmed
            if state in (State.HOVER, State.MOVE) and time.monotonic() - at < CLICK_SHOWN_S:
                return click
            return active.machine.look(self._now) if state is State.PRESSED and active else state

    @property
    def notice(self):
        """Something the person should know, or None."""
        if self._error:
            return f"Control stopped: {self._error}"
        if self.settings.pause and any(f.fist.is_ready for f in list(self._followers)):
            return "Open your hand to go on" if self.paused else "Open your hand to pause"
        if self.paused:
            return "PAUSED. Make a fist for a second, then open it. Or press p."
        active = self._active
        if active and active.machine.will_drag(self._now):
            return "Move to drag"
        if self.ignored_side:
            return f"Ignoring the {self.ignored_side} hand"
        return None

    @property
    def hint(self):
        """A few words to show by the pointer, or None. Never waits, because the screen asks often."""
        if self._error:
            return "Wisp stopped. Turn it off and on again."
        if self.settings.pause and any(f.fist.is_ready for f in list(self._followers)):
            return "Open your hand to go on" if self.paused else "Open your hand to pause"
        active = self._active
        if active and active.machine.held_long_enough(self._now):
            return "Move to drag"
        if self._last_wave and self._now - self._last_wave[0] < RETURN_S:
            return self._switched_to  # for as long as the way back does not count
        return None

    def apply(self, settings):
        with self._lock:
            changes_pointer = settings.pointer != self.settings.pointer
            if settings.finger_point != self.settings.finger_point:
                self._moving = False  # begin again from where the pointer is
            self.settings = self._mover.settings = self._finger.settings = self._scroller.settings = settings
            for follower in self._followers:
                follower.apply(settings)
                if changes_pointer and follower.machine.state in (*PINCHING, State.LOST):
                    follower.machine.let_go(self._now)
                    self._run_actions(follower.machine.take_actions(), self._now)
            if changes_pointer:
                self._nobody_has_control()
            if self.paused and not settings.pause:
                self.toggle_pause()  # nobody should be stuck in a pause they can no longer end by hand

    def toggle_pause(self):
        with self._lock:
            for follower in self._followers:
                if follower.machine.state in (*PINCHING, State.LOST):
                    follower.machine.let_go(self._now)
                    self._run_actions(follower.machine.take_actions(), self._now)
            self._mouse.release_all()
            self._scroller.catch()
            self._nobody_has_control()
            self.paused = not self.paused
            self.last_action = "pause" if self.paused else "resume"

    def handle(self, result, seen=None):
        """Runs on the tracking thread, so a failure here must never stop tracking.

        `seen` is for replays that have already measured the hands.
        """
        with self._lock:
            self._last_result_at = time.monotonic()
            if self._error or self._stopped:
                return
            if seen is None:
                self.recent.add(result)
            try:
                self._handle(result.captured_at, measure_hands(result, self.model) if seen is None else seen)
            except Exception as error:
                log.error("Controlling the mouse")
                self._drop_everything()
                now = result.captured_at
                if len(self._errors_at) == MOST_ERRORS and now - self._errors_at[0] < ERRORS_WITHIN_S:
                    self._error = str(error) or type(error).__name__
                self._errors_at.append(now)

    def stop(self):
        with self._lock:
            self._stopped = True
            self._drop_everything()
        self._glider.stop()
        self._scroller.stop()
        self._watchdog_stop.set()
        if self._watchdog is not None:
            self._watchdog.join(timeout=1)

    def _handle(self, now, seen):
        self._now = now
        self._follow(now, seen)
        wanted = any(f.machine.state is not State.NO_HAND for f in self._followers)
        self.ignored_side = seen[0][1].lower() if seen and not wanted else None

        if self.settings.pause and any(f.opened_fist for f in self._followers):
            self.toggle_pause()
        if self.paused:
            self._do_nothing(now)
        elif self._active:
            self._carry_out(now, self._active)
        self._followers = [f for f in self._followers if f.machine.state is not State.NO_HAND]
        if self.paused:
            return
        self._choose_active(now)
        self._look_for_waves(now)

    def _do_nothing(self, now):
        """Keep watching the hands, but drop whatever they do."""
        for follower in self._followers:
            if follower.machine.state in PINCHING:
                follower.machine.let_go(now)
            follower.machine.take_actions()

    def _look_for_waves(self, now):
        follower = next((f for f in self._followers if f.waved), None)
        if follower is None or not self.settings.waves:
            return
        if self._active not in (None, follower):
            return  # the other hand is busy
        direction = follower.waved
        self._last_wave = now, 1 if direction == "right" else -1
        follower.machine.let_go(now)  # blur can look like a pinch, so drop it
        self._run_actions(follower.machine.take_actions(), now)
        self._nobody_has_control()
        forward = (direction == "left") == (self.settings.wave_left == "next")
        self._mouse.switch_desktop(forward)
        self.last_action = "next desktop" if forward else "previous desktop"
        self._switched_to = self.last_action.capitalize()
        self.recent.note(now, self.last_action)

    @property
    def _points(self):
        return self.settings.pointer == "finger"

    def _point(self, now, active):
        """The index finger moves the pointer whenever it points. A pinch is only the button."""
        before, state = self._pointed, active.machine.state
        self._pointed = state
        features, pinched = active.features, state in PINCHING
        anchor = features.knuckle if self.settings.finger_point == "knuckle" else features.finger
        if state is State.LOST or not (pinched or active.pose.is_on):
            self._moving = False
        elif not self._moving or self._was_moved_by_someone():
            self._glider.finish()
            self._sent = self._mouse.position()
            self._finger.begin(now, anchor, self._sent)
            self._moving = True
        elif pinched and before not in PINCHING:
            self._caught_page = self._scroller.catch()
            self._show(self._finger.go_back(now, self.settings.finger_back_ms / 1000))
        elif state is State.DRAG and before is State.DRAG:
            if active.machine.is_opening and self._finger.has_settled(now):
                self._finger.wait(now, anchor, features.scale)
            else:
                self._show(self._finger.move(now, anchor, features.scale, onwards=active.machine.is_opening))
            self.last_action = "drag"
        elif before is State.DRAG:
            self._show(self._finger.end(now, active.machine.opened_at))
        elif pinched or active.pose.is_ending or now < self._hold_until:
            self._finger.wait(now, anchor, features.scale)
        else:
            self._show(self._finger.move(now, anchor, features.scale))
        if before in PINCHING and not pinched:
            self._hold_until = now + HOLD_S

    def _show(self, point):
        if point != self._sent:  # a still finger leaves the pointer to the real mouse
            self._sent = point
            self._go(point)

    def _was_moved_by_someone(self):
        if self._sent is None or self._glider.is_busy:
            return False
        x, y = self._mouse.position()
        return max(abs(x - self._sent[0]), abs(y - self._sent[1])) > OWN_PIXELS

    def _carry_out(self, now, active):
        state = active.machine.state
        if self._points:
            self._point(now, active)
            self._scroll(now, active)
            self._run_actions(active.machine.take_actions(), now)
            return
        if state in FOLLOWING:
            features = active.features
            anchor = self._anchor(features, active.machine, starting=not self._moving)
            if self._moving and active.machine.is_opening and self._mover.has_settled(now):
                self._mover.wait(now, anchor, features.scale)
            elif self._moving:
                self._go(self._mover.move(now, anchor, features.scale, onwards=active.machine.is_opening))
            else:
                self._glider.finish()
                self._mover.begin(now, anchor, self._mouse.position())
                self._moving = True
            if state is State.DRAG:
                self.last_action = "drag"
        elif self._moving:
            self._moving = False
            if state is State.HOVER:
                self._go(self._mover.end(now, active.machine.opened_at))
        self._scroll(now, active)
        self._run_actions(active.machine.take_actions(), now)

    def _scroll(self, now, active):
        if active.machine.state is State.SCROLL:
            features = active.features
            anchor = self._anchor(features, active.machine, starting=self._stroke is None)
            if self._stroke is None:
                self._scroller.catch()
                self._stroke = Stroke(self.settings, now, anchor)
            else:
                self._scroller.push(self._stroke.move(now, anchor, features.scale, active.machine.is_opening))
            self.last_action = "scroll"
        elif self._stroke is not None:
            # Opening the fingers changes the movement, so throw the page with the speed from before.
            self._scroller.throw(self._stroke.throw_speed(active.machine.opened_at or now))
            self._stroke = None

    def _anchor(self, features, machine, starting):
        """The point that the pointer or the page follows.

        It is the pinch itself, so that bending a resting wrist is enough. Opening the
        fingers moves that point too, so from then on only the palm counts.
        """
        grip = features.middle_grip if machine.uses_middle_finger else features.index_grip
        if starting or self._last_points is None:
            self._followed = grip
        else:
            last_grip, last_palm = self._last_points
            if self.settings.anchor == "palm" or machine.opened_at is not None:
                self._followed = self._followed + (features.palm - last_palm)
            else:
                self._followed = self._followed + (grip - last_grip)
        self._last_points = grip, features.palm
        return self._followed

    def _run_actions(self, actions, now=0.0):
        if not actions:
            return
        self._glider.finish()  # buttons act where the pointer ends up, not on the way there
        for action in actions:
            self.recent.note(now, action.value)
            if action is Action.LEFT_DOWN:
                self._start_watchdog()
                self._mouse.start_drag()
            elif action is Action.LEFT_UP:
                self._mouse.left_up()
            elif action is Action.CLICK:
                self._mouse.click()
            elif self._caught_page:
                continue  # touching a gliding page only stops it
            else:
                self._mouse.right_click()
            if action not in (Action.LEFT_DOWN, Action.LEFT_UP):
                self.last_action = action.value
                self._confirmed = Look.CLICKED if action is Action.CLICK else Look.RIGHT_CLICKED, time.monotonic()
            if action is Action.CLICK:
                if now - self._clicked_at < self.settings.double_click_ms / 1000:
                    self.last_action = "double-click"
                self._clicked_at = now

    def _drop_everything(self):
        self._glider.cancel()
        self._scroller.catch()
        self._mouse.release_all()
        self._followers = []
        self._nobody_has_control()

    def _nobody_has_control(self):
        self._active, self._moving, self._stroke = None, False, None

    def _start_watchdog(self):
        if self._watchdog is None:
            self._watchdog = threading.Thread(target=self._watch, name="wisp-watchdog", daemon=True)
            self._watchdog.start()

    def _watch(self):
        """Release the button if results stop coming, for example when the camera freezes."""
        while not self._watchdog_stop.wait(0.1):
            with self._lock:
                stalled = time.monotonic() - self._last_result_at > STALLED_AFTER_S
                if stalled and self._mouse.left_is_down:
                    self._drop_everything()

    def _follow(self, now, seen):
        """Match each hand to the nearest one from before, then update them all."""
        pairs = sorted(
            (_apart(f.features, features), i, j)
            for i, f in enumerate(self._followers)
            for j, (features, _) in enumerate(seen)
        )
        matches = {}
        for distance, i, j in pairs:
            reach = SAME_HAND_WITHIN + FASTEST * (now - self._followers[i].seen_at)
            if distance < reach and i not in matches and j not in matches.values():
                matches[i] = j
        for i, follower in enumerate(self._followers):
            follower.update(now, *(seen[matches[i]] if i in matches else (None, None)))
        for j, (features, side) in enumerate(seen):
            if j not in matches.values():
                self._followers.append(_Follower(self.settings))
                self._followers[-1].wave.remember(self._last_wave)
                self._followers[-1].update(now, features, side)

    def _choose_active(self, now):
        def wants_control(follower):
            state = follower.machine.state
            return state in PINCHING or (self._points and follower.pose.is_on and state is not State.NO_HAND)

        if self._active and not wants_control(self._active) and self._active.machine.state is not State.LOST:
            self._active, self._moving = None, False
        for follower in self._followers:
            if not wants_control(follower) or follower is self._active:
                continue
            if self._active is None:
                self._active, self._pointed = follower, State.HOVER
                if follower.machine.state in PINCHING:
                    self._caught_page = self._scroller.catch()
            elif follower.machine.state in PINCHING:
                follower.machine.let_go(now)

    def _go(self, point):
        if self.settings.glide:
            self._glider.go(point)
        else:
            self._mouse.move_to(*point)


def measure_hands(result, model=None):
    """The measurements and side of each hand, without hands that were found twice.

    The largest comes first and wins. A ghost on a real hand is about half its size,
    but the tracker is often just as sure of it.
    """
    seen = [(measure(h, result.aspect, model), h.handedness) for h in result.hands]
    return _without_duplicates(sorted(seen, key=lambda s: -s[0].scale))


def _apart(a, b):
    """Distance between two palms, in hand sizes."""
    return float(np.linalg.norm(a.palm - b.palm)) / max(a.scale, b.scale)


def _without_duplicates(seen):
    kept = []
    for features, side in seen:
        if all(_apart(features, other) > DUPLICATE_WITHIN for other, _ in kept):
            kept.append((features, side))
    return kept


class Glider:
    """Splits each pointer move into small steps.

    The camera gives 30 positions a second and the screen shows at least 60, so
    jumping straight to each one looks choppy. The last step lands two thirds of
    the way through `duration_ms`.
    """

    def __init__(self, mouse, duration_ms):
        self._mouse = mouse
        self._pause_s = duration_ms / 1000 / GLIDE_STEPS
        self._changed = threading.Condition()
        self._start = self._end = None
        self._step = GLIDE_STEPS
        self._stopping = False
        self._thread = None

    @property
    def is_busy(self):
        return self._step < GLIDE_STEPS

    def go(self, point):
        with self._changed:
            self._start, self._end, self._step = self._mouse.position(), point, 0
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="wisp-glide", daemon=True)
                self._thread.start()
            self._changed.notify()

    def finish(self):
        """Jump to the end of the current glide."""
        with self._changed:
            if self._step < GLIDE_STEPS:
                self._step = GLIDE_STEPS
                self._mouse.move_to(*self._end)

    def cancel(self):
        """Stop where the pointer is now."""
        with self._changed:
            self._step = GLIDE_STEPS

    def stop(self):
        self.finish()
        with self._changed:
            self._stopping = True
            self._changed.notify()
        if self._thread is not None:
            self._thread.join(timeout=1)
            self._thread = None

    def _run(self):
        with self._changed:
            while True:
                self._changed.wait_for(lambda: self._stopping or self._step < GLIDE_STEPS)
                if self._stopping:
                    return
                self._step += 1
                part = self._step / GLIDE_STEPS
                try:
                    self._mouse.move_to(
                        *(round(a + (b - a) * part) for a, b in zip(self._start, self._end))
                    )
                except Exception:  # the next move must still work
                    log.error("Moving the pointer")
                    self._step = GLIDE_STEPS
                if self._step < GLIDE_STEPS:
                    # Wakes early when a newer target arrives.
                    self._changed.wait(self._pause_s)


def adjust(settings, key):
    """Settings after a live tuning key, or the same ones if the key does nothing."""
    s = settings
    speed = "finger_speed" if s.pointer == "finger" else "speed"
    if key in ("+", "="):
        return replace(s, **{speed: min(getattr(s, speed) * 1.1, 10)})
    if key == "-":
        return replace(s, **{speed: max(getattr(s, speed) / 1.1, 0.2)})
    if key == "]":
        return replace(s, min_cutoff=max(s.min_cutoff / 1.2, 0.1))
    if key == "[":
        return replace(s, min_cutoff=min(s.min_cutoff * 1.2, 10))
    if key == "r":
        return Settings(hand=s.hand)
    if key == ".":
        return replace(s, tap_max_ms=min(s.tap_max_ms + 50, 1500))
    if key == ",":
        return replace(s, tap_max_ms=max(s.tap_max_ms - 50, 150))
    if key == "0":
        return replace(s, scroll_speed=min(s.scroll_speed * 1.15, 10))
    if key == "9":
        return replace(s, scroll_speed=max(s.scroll_speed / 1.15, 0.1))
    if key == "g":
        return replace(s, glide=not s.glide)
    if key == "i":
        return replace(s, pointer="finger" if s.pointer == "pinch" else "pinch")
    if key == "u":
        return replace(s, finger_point="tip" if s.finger_point == "knuckle" else "knuckle")
    if key == "k":
        return replace(s, anchor="palm" if s.anchor == "pinch" else "pinch")
    return settings
