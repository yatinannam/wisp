"""Connects the camera to the tracker and keeps the latest numbers."""

import threading
import time
from dataclasses import dataclass

from wisp import log, power
from wisp.camera import Frame
from wisp.stats import CpuMeter, DelayMeter, RateMeter, low_light_warning
from wisp.tracker import Tracker, TrackResult

CPU_REFRESH_S = 1.0
AFTER_ERROR_S = 0.5  # before a new tracker is made
ERRORS_TO_REPORT = 3  # in a row
IDLE_PAUSE_S = 0.2  # between looks for a hand when there has been none for a while


@dataclass(frozen=True)
class Snapshot:
    frame: Frame | None
    result: TrackResult | None
    camera_fps: float
    tracking_fps: float
    delay_ms: float | None  # from frame arrival to result, median
    delay_p95_ms: float | None
    cpu_percent: float
    camera_status: str
    warning: str | None
    idle: bool = False  # no hand for a while, so looking less often


class Pipeline:
    """One frame is tracked at a time, always the newest, so delay cannot build up."""

    def __init__(self, camera, tracker_factory=Tracker, result_timeout_s=1.0, on_result=None, idle_after_s=10.0):
        self._camera = camera
        self._on_result = on_result  # called on the tracking thread
        self._make_tracker = tracker_factory
        self._result_timeout_s = result_timeout_s
        self._idle_after_s = idle_after_s
        self._hand_seen_at = 0.0
        self._idle = False
        self._tracker = None
        self._thread = None
        self._result = None
        self._free = threading.Event()
        self._stopping = threading.Event()
        self._tracking = RateMeter()
        self._delay = DelayMeter()
        self._cpu = CpuMeter()
        self._cpu_percent = 0.0
        self._cpu_read_at = self._started_at = 0.0
        self._errors = 0  # of the tracker, in a row

    def start(self):
        self._tracker = self._make_tracker(self._finished)
        try:
            self._camera.start()
        except Exception:
            self._tracker.close()
            raise
        power.allow_background_slowdown(False)
        self._started_at = self._cpu_read_at = self._hand_seen_at = time.perf_counter()
        self._cpu.percent()
        self._free.set()
        self._thread = threading.Thread(target=self._run, name="wisp-tracking", daemon=True)
        self._thread.start()

    def stop(self):
        self._stopping.set()
        self._free.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None
        self._camera.stop()
        if self._tracker is not None:
            self._tracker.close()
        power.allow_background_slowdown(True)

    def snapshot(self):
        now = time.perf_counter()
        if now - self._cpu_read_at >= CPU_REFRESH_S:
            self._cpu_percent, self._cpu_read_at = self._cpu.percent(), now
        status, camera_fps = self._camera.status, self._camera.fps()
        if status == "lost":
            warning = "Camera lost. Trying to reconnect."
        elif self._errors >= ERRORS_TO_REPORT:
            warning = "Hand tracking keeps failing. Turn Wisp off and on again."
        else:
            warning = low_light_warning(camera_fps, now - self._started_at)
        return Snapshot(
            frame=self._camera.latest(),
            result=self._result,
            camera_fps=camera_fps,
            tracking_fps=self._tracking.rate(now),
            delay_ms=self._delay.median(),
            delay_p95_ms=self._delay.p95(),
            cpu_percent=self._cpu_percent,
            camera_status=status,
            idle=self._idle,
            warning=warning,
        )

    def _run(self):
        last = 0
        while not self._stopping.is_set():
            # The timeout covers a result that never comes back.
            self._free.wait(self._result_timeout_s)
            self._rest_if_idle()
            frame = self._camera.next_frame(after=last, timeout=0.2)
            if frame is None or self._stopping.is_set():
                continue
            last = frame.number
            self._free.clear()
            try:
                self._tracker.submit(frame)
            except Exception:
                log.error("Hand tracking failed")
                self._errors += 1
                self._replace_tracker()

    def _replace_tracker(self):
        """MediaPipe does not recover from an error, so start it afresh."""
        try:
            self._tracker.close()
        except Exception:
            log.error("Closing the failed tracker")
        self._stopping.wait(AFTER_ERROR_S)
        try:
            self._tracker = self._make_tracker(self._finished)
        except Exception:
            log.error("Starting hand tracking again")
        self._free.set()

    def _rest_if_idle(self):
        idle = time.perf_counter() - self._hand_seen_at > self._idle_after_s
        if idle != self._idle:
            self._idle = idle
            power.allow_background_slowdown(idle)
        if idle:
            self._stopping.wait(IDLE_PAUSE_S)

    def _finished(self, result):
        self._result, self._errors = result, 0
        if result.hands:
            self._hand_seen_at = result.finished_at
        self._tracking.tick(result.finished_at)
        self._delay.add((result.finished_at - result.captured_at) * 1000)
        try:
            if self._on_result is not None:
                self._on_result(result)
        finally:
            self._free.set()
