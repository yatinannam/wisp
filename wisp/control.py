"""Connects tracking results to the mouse."""

import threading
import traceback
from dataclasses import replace

from wisp.cursor import CursorMover
from wisp.features import measure
from wisp.gestures import GestureMachine, State

GLIDE_STEPS = 3


class DryMouse:
    """Remembers where the pointer would be, without moving it."""

    def __init__(self, at=(0, 0)):
        self._at = at

    def position(self):
        return self._at

    def move_to(self, x, y):
        self._at = (x, y)


class Controller:
    """Takes one tracking result at a time and moves the mouse to match."""

    def __init__(self, settings, mouse, screens):
        self._machine = GestureMachine(settings)
        self._mover = CursorMover(settings, screens)
        self._mouse = mouse
        self._glider = Glider(mouse, settings.glide_ms)
        self._moving = False
        self._error = None
        self._ignored_side = None
        self.settings = settings

    @property
    def state(self):
        return self._machine.state

    @property
    def notice(self):
        """Something the person should know, or None."""
        if self._error:
            return f"Control stopped: {self._error}"
        if self._ignored_side:
            return f"Ignoring the {self._ignored_side} hand"
        return None

    def apply(self, settings):
        self.settings = self._machine.settings = self._mover.settings = settings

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
        now, hand = result.captured_at, result.hand
        features = measure(hand, result.aspect) if hand else None
        state = self._machine.update(now, features, hand.handedness if hand else None)
        self._ignored_side = hand.handedness.lower() if hand and state is State.NO_HAND else None

        if state is State.MOVE:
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

    def _go(self, point):
        if self.settings.glide:
            self._glider.go(point)
        else:
            self._mouse.move_to(*point)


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
    if key == "g":
        return replace(s, glide=not s.glide)
    if key == "k":
        return replace(s, anchor="knuckle" if s.anchor == "palm" else "palm")
    return settings
