"""Meters for frame rate, delay and CPU use. Safe to use from several threads."""

import os
import statistics
import threading
import time
from collections import deque

LOW_FPS = 24
CAMERA_SETTLE_S = 3.0


class RateMeter:
    """Events per second over the last few seconds."""

    def __init__(self, window_s=2.0):
        self._window_s = window_s
        self._ticks = deque()
        self._first = None
        self._lock = threading.Lock()

    def tick(self, now):
        with self._lock:
            if self._first is None:
                self._first = now
            self._ticks.append(now)
            self._drop_old(now)

    def rate(self, now):
        with self._lock:
            self._drop_old(now)
            if not self._ticks:
                return 0.0
            running_s = now - self._first
            if running_s >= self._window_s:
                return len(self._ticks) / self._window_s
            # The first frame starts the clock, so it is not part of the count.
            return (len(self._ticks) - 1) / running_s if running_s > 0 else 0.0

    def _drop_old(self, now):
        while self._ticks and self._ticks[0] <= now - self._window_s:
            self._ticks.popleft()


class DelayMeter:
    """Median and 95th percentile of the most recent delays, in milliseconds."""

    def __init__(self, size=120):
        self._values = deque(maxlen=size)
        self._lock = threading.Lock()

    def add(self, ms):
        with self._lock:
            self._values.append(ms)

    def median(self):
        values = self._sorted()
        return statistics.median(values) if values else None

    def p95(self):
        values = self._sorted()
        return values[int(0.95 * (len(values) - 1))] if values else None

    def _sorted(self):
        with self._lock:
            return sorted(self._values)


class CpuMeter:
    """This program's CPU use as a share of the whole processor."""

    def __init__(self, clock=time.perf_counter, cpu_clock=time.process_time, threads=None):
        self._clock = clock
        self._cpu_clock = cpu_clock
        self._threads = threads or os.cpu_count() or 1
        self._wall = clock()
        self._cpu = cpu_clock()

    def percent(self):
        """CPU use since the last call, from 0 to 100."""
        wall, cpu = self._clock(), self._cpu_clock()
        elapsed, used = wall - self._wall, cpu - self._cpu
        self._wall, self._cpu = wall, cpu
        return 100 * used / elapsed / self._threads if elapsed > 0 else 0.0


def low_light_warning(camera_fps, running_s):
    """A message when the camera is too slow, or None. Dim rooms are the usual cause."""
    if running_s < CAMERA_SETTLE_S or camera_fps >= LOW_FPS:
        return None
    if camera_fps == 0:
        return "The camera has stopped sending pictures."
    return f"Camera is slow: {camera_fps:.0f} frames per second. Try adding more light."
