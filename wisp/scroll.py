"""Scrolls by grabbing the page, like on a phone.

While the thumb and middle finger are closed, the page follows the hand. Letting go
while moving throws the page, and it glides to a stop. The next pinch catches it.
"""

import math
import threading
import time
from collections import deque

import numpy as np

from wisp import log
from wisp.cursor import HandMotion

NOTCH = 120  # wheel units in one click of a real wheel
TICK_S = 1 / 120
CATCH_UP_S = 0.035  # spreads the camera's 30 positions a second into even steps
SMALLEST_STEP = 2
SIDEWAYS = 2  # a stroke must go this many times further across than up or down to scroll sideways
AXIS_AFTER = 0.06  # hand sizes of movement before choosing
LOOK_BACK_S = 0.1  # the end of a stroke that decides how hard the page is thrown
SLOWEST_THROW = 4 * NOTCH  # units per second. Slower than this, the page just stops.
FASTEST_THROW = 60 * NOTCH
AT_REST = NOTCH / 2


class Stroke:
    """The hand movement of one pinch, in wheel units."""

    def __init__(self, settings, now, anchor):
        self._settings = settings
        self._motion = HandMotion(settings, now, anchor)
        self._before_choice = np.zeros(2)  # movement before it is clear which way the page goes
        self._axis = None  # 0 for across, 1 for up and down
        self._gone = np.zeros(2)
        self._path = deque([(now, self._gone)])

    def move(self, now, anchor, scale, onwards=False):
        """Units to scroll for a hand that is now at `anchor`."""
        moved = self._motion.moved(now, anchor, scale, onwards)
        if moved is None:
            return np.zeros(2)
        if self._axis is None:
            self._before_choice += moved
            across, down = np.abs(self._before_choice)
            if max(across, down) < AXIS_AFTER:
                return np.zeros(2)
            self._axis = 0 if across > SIDEWAYS * down else 1
            moved = self._before_choice
        s = self._settings
        gain = self._motion.gain(s.scroll_slow, s.scroll_fast) * s.scroll_speed * NOTCH
        units = np.zeros(2)
        # The wheel counts right and up as positive. Moving the page right shows what is to the left.
        units[self._axis] = moved[self._axis] * gain * (-1 if self._axis == 0 else 1)
        if not s.scroll_natural:
            units = -units
        self._gone = self._gone + units
        self._path.append((now, self._gone))
        while self._path[0][0] < now - 1:
            self._path.popleft()
        return units

    def throw_speed(self, time):
        """Units per second just before `time`, or none if the hand was already on its way back."""
        end_time, end = self._at(time)
        start_time, start = self._at(end_time - LOOK_BACK_S)
        speed = (end - start) / max(end_time - start_time, LOOK_BACK_S / 2)
        return speed if speed @ self._gone > 0 else np.zeros(2)

    def _at(self, time):
        return next((p for p in reversed(self._path) if p[0] <= time + 1e-6), self._path[0])


class Scroller:
    """Sends the wheel steps from its own thread, so they are smaller and more even than the camera's."""

    def __init__(self, mouse, settings):
        self.settings = settings
        self._mouse = mouse
        self._waiting = np.zeros(2)  # units still to send, across and up
        self._speed = np.zeros(2)  # of a thrown page, in units per second
        self._changed = threading.Condition()
        self._stopping = False
        self._thread = None

    @property
    def is_gliding(self):
        return bool(self._speed.any())

    def push(self, units):
        with self._changed:
            self._waiting = self._waiting + units
            self._wake()

    def throw(self, speed):
        speed = np.array(speed, float)
        fastest = np.abs(speed).max()
        if fastest < SLOWEST_THROW:
            return
        with self._changed:
            self._speed = speed * min(1, FASTEST_THROW / fastest)
            self._wake()

    def catch(self):
        """Stop the page where it is. True if it was gliding."""
        with self._changed:
            was_gliding = self.is_gliding
            self._waiting, self._speed = np.zeros(2), np.zeros(2)
        return was_gliding

    def stop(self):
        self.catch()
        with self._changed:
            self._stopping = True
            self._changed.notify()
        if self._thread is not None:
            self._thread.join(timeout=1)
            self._thread = None

    def advance(self, seconds):
        """Send what is due after this much time."""
        with self._changed:
            if self.is_gliding:
                self._waiting = self._waiting + self._speed * seconds
                self._speed = self._speed * math.exp(-seconds / (self.settings.scroll_glide_ms / 1000))
                if np.abs(self._speed).max() < AT_REST:
                    self._speed = np.zeros(2)
            part = 1 - math.exp(-seconds / CATCH_UP_S)
            sizes = np.abs(self._waiting)
            due = np.where(sizes < SMALLEST_STEP, 0, np.minimum(sizes, np.maximum(SMALLEST_STEP, sizes * part)))
            steps = (np.sign(self._waiting) * np.floor(due)).astype(int)
            if steps.any():
                self._waiting = self._waiting - steps
                self._mouse.scroll(int(steps[0]), int(steps[1]))

    def _is_busy(self):
        return self.is_gliding or bool((np.abs(self._waiting) >= SMALLEST_STEP).any())

    def _wake(self):
        if self._thread is None and not self._stopping:
            self._thread = threading.Thread(target=self._run, name="wisp-scroll", daemon=True)
            self._thread.start()
        self._changed.notify()

    def _run(self):
        with self._changed:
            while True:
                self._changed.wait_for(lambda: self._stopping or self._is_busy())
                last = time.perf_counter()
                while self._is_busy() and not self._stopping:
                    self._changed.wait(TICK_S)
                    now = time.perf_counter()
                    try:
                        self.advance(min(now - last, 0.05))
                    except Exception:  # the next scroll must still work
                        log.error("Scrolling")
                        self._speed, self._waiting = np.zeros(2), np.zeros(2)
                    last = now
                if self._stopping:
                    return
