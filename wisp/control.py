"""Connects tracking results to the mouse."""

import threading
import traceback
from dataclasses import replace

import numpy as np

from wisp.config import Settings
from wisp.cursor import CursorMover
from wisp.features import measure
from wisp.gestures import GestureMachine, State

GLIDE_STEPS = 3
SAME_HAND_WITHIN = 1.5  # hand sizes a hand can move between two results
DUPLICATE_WITHIN = 0.5  # closer than this, two hands are one hand found twice
PINCHING = (State.PRESSED, State.MOVE)
READINESS = (State.NO_HAND, State.ARMING, State.LOST, State.HOVER, State.PRESSED, State.MOVE)


class DryMouse:
    """Remembers where the pointer would be, without moving it."""

    def __init__(self, at=(0, 0)):
        self._at = at

    def position(self):
        return self._at

    def move_to(self, x, y):
        self._at = (x, y)


class _Follower:
    """One visible hand and what it is doing."""

    def __init__(self, settings):
        self.machine = GestureMachine(settings)
        self.features = None

    def update(self, now, features, side):
        self.features = features or self.features
        return self.machine.update(now, features, side)


class Controller:
    """Takes one tracking result at a time and moves the mouse to match.

    Either hand can be used. The first to pinch controls the pointer until it lets go.
    """

    def __init__(self, settings, mouse, screens):
        self._followers = []
        self._active = None  # the follower that is pinching
        self._mover = CursorMover(settings, screens)
        self._mouse = mouse
        self._glider = Glider(mouse, settings.glide_ms)
        self._moving = False
        self._error = None
        self._ignored_side = None
        self.settings = settings

    @property
    def state(self):
        if self._active:
            return self._active.machine.state
        states = [f.machine.state for f in self._followers]
        return max(states, key=READINESS.index, default=State.NO_HAND)

    @property
    def notice(self):
        """Something the person should know, or None."""
        if self._error:
            return f"Control stopped: {self._error}"
        if self._ignored_side:
            return f"Ignoring the {self._ignored_side} hand"
        return None

    def apply(self, settings):
        self.settings = self._mover.settings = settings
        for follower in self._followers:
            follower.machine.settings = settings

    def handle(self, result):
        """Runs on the tracking thread, so a failure here must never stop tracking."""
        if self._error:
            return
        try:
            self._handle(result)
        except Exception as error:
            traceback.print_exc()
            self._error = str(error) or type(error).__name__

    def stop(self):
        self._glider.stop()

    def _handle(self, result):
        now = result.captured_at
        hands = sorted(result.hands, key=lambda h: -h.score)
        seen = _without_duplicates([(measure(h, result.aspect), h.handedness) for h in hands])
        self._follow(now, seen)
        wanted = any(f.machine.state is not State.NO_HAND for f in self._followers)
        self._ignored_side = seen[0][1].lower() if seen and not wanted else None
        self._followers = [f for f in self._followers if f.machine.state is not State.NO_HAND]

        self._choose_active(now)
        state = self._active.machine.state if self._active else State.HOVER
        if state is State.MOVE:
            features = self._active.features
            anchor = features.palm if self.settings.anchor == "palm" else features.knuckle
            if self._moving:
                self._go(self._mover.move(now, anchor, features.scale))
            else:
                self._glider.finish()
                self._mover.begin(now, anchor, self._mouse.position())
                self._moving = True
        elif self._moving:
            self._moving = False
            if state is State.HOVER:
                self._go(self._mover.end(now))

    def _follow(self, now, seen):
        """Match each hand to the nearest one from before, then update them all."""
        pairs = sorted(
            (_apart(f.features, features), i, j)
            for i, f in enumerate(self._followers)
            for j, (features, _) in enumerate(seen)
        )
        matches = {}
        for distance, i, j in pairs:
            if distance < SAME_HAND_WITHIN and i not in matches and j not in matches.values():
                matches[i] = j
        for i, follower in enumerate(self._followers):
            follower.update(now, *(seen[matches[i]] if i in matches else (None, None)))
        for j, (features, side) in enumerate(seen):
            if j not in matches.values():
                self._followers.append(_Follower(self.settings))
                self._followers[-1].update(now, features, side)

    def _choose_active(self, now):
        if self._active and self._active.machine.state not in (*PINCHING, State.LOST):
            self._active = None
        for follower in self._followers:
            if follower.machine.state not in PINCHING or follower is self._active:
                continue
            if self._active:
                follower.machine.let_go(now)
            else:
                self._active = follower

    def _go(self, point):
        if self.settings.glide:
            self._glider.go(point)
        else:
            self._mouse.move_to(*point)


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
                self._mouse.move_to(
                    *(round(a + (b - a) * part) for a, b in zip(self._start, self._end))
                )
                if self._step < GLIDE_STEPS:
                    # Wakes early when a newer target arrives.
                    self._changed.wait(self._pause_s)


def adjust(settings, key):
    """Settings after a live tuning key, or the same ones if the key does nothing."""
    s = settings
    if key in ("+", "="):
        return replace(s, speed=min(s.speed * 1.1, 10))
    if key == "-":
        return replace(s, speed=max(s.speed / 1.1, 0.2))
    if key == "]":
        return replace(s, min_cutoff=max(s.min_cutoff / 1.2, 0.1))
    if key == "[":
        return replace(s, min_cutoff=min(s.min_cutoff * 1.2, 10))
    if key == "r":
        return Settings(hand=s.hand)
    if key == "g":
        return replace(s, glide=not s.glide)
    if key == "k":
        return replace(s, anchor="knuckle" if s.anchor == "palm" else "palm")
    return settings
