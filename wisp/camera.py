"""Find, choose and read webcams. Frames stay in memory and are never saved."""

import os
import threading
import time
from dataclasses import dataclass

# Without this, opening a camera through Media Foundation can take many seconds.
os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")

import cv2
import numpy as np
from cv2_enumerate_cameras import enumerate_cameras

from wisp.stats import RateMeter, SteadyClock

FAILED_READS_BEFORE_REOPEN = 10


class CameraError(Exception):
    """A camera problem, worded for the person using Wisp."""


@dataclass(frozen=True)
class CameraInfo:
    index: int
    name: str
    is_virtual: bool


@dataclass(frozen=True)
class Frame:
    image: np.ndarray  # BGR
    captured_at: float  # time.perf_counter(), evened out by SteadyClock
    number: int


def list_cameras():
    """Cameras in Media Foundation order. Ones without USB hardware IDs count as virtual."""
    return [
        CameraInfo(c.index, c.name, is_virtual=c.vid is None)
        for c in enumerate_cameras(cv2.CAP_MSMF)
    ]


def choose_camera(cameras, wanted=None):
    """The camera whose name contains `wanted`, or the first real one."""
    if not cameras:
        raise CameraError("No camera was found.")
    if wanted is None:
        return next((c for c in cameras if not c.is_virtual), cameras[0])
    for camera in cameras:
        if wanted.casefold() in camera.name.casefold():
            return camera
    names = ", ".join(c.name for c in cameras)
    raise CameraError(f'No camera matches "{wanted}". Available: {names}.')


def _attempts(info):
    yield info.index, cv2.CAP_MSMF
    # The same camera can have a different number in DirectShow.
    for camera in enumerate_cameras(cv2.CAP_DSHOW):
        if camera.name == info.name:
            yield camera.index, camera.backend


def open_capture(info, width, height, fps):
    """An opened cv2.VideoCapture, or None.

    Media Foundation goes first because DirectShow often returns black frames
    after its size is changed.
    """
    for index, backend in _attempts(info):
        capture = cv2.VideoCapture(index, backend)
        if capture.isOpened():
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            capture.set(cv2.CAP_PROP_FPS, fps)
            return capture
        capture.release()
    return None


class Camera:
    """Reads a camera on its own thread and keeps only the newest frame."""

    def __init__(self, info, width=640, height=480, fps=30, opener=open_capture, retry_s=1.0):
        self.info = info
        self.status = "starting"  # then "running" or "lost"
        self._open = lambda: opener(info, width, height, fps)
        self._retry_s = retry_s
        self._capture = None
        self._frame = None
        self._rate = RateMeter()
        self._clock = SteadyClock()
        self._changed = threading.Condition()
        self._stopping = threading.Event()
        self._thread = None

    def start(self):
        self._capture = self._open()
        if self._capture is None:
            raise CameraError(
                f'Could not open "{self.info.name}". Close any other app that is using it, '
                "and check that Windows lets desktop apps use the camera."
            )
        self._thread = threading.Thread(target=self._run, name="wisp-camera", daemon=True)
        self._thread.start()

    def fps(self):
        return self._rate.rate(time.perf_counter())

    def latest(self):
        return self._frame

    def next_frame(self, after, timeout):
        """The newest frame numbered above `after`, or None if none arrives in time."""
        with self._changed:
            self._changed.wait_for(lambda: self._is_newer(after), timeout)
            return self._frame if self._is_newer(after) else None

    def stop(self):
        self._stopping.set()
        if self._thread is not None:
            self._thread.join(timeout=3)
            self._thread = None

    def _is_newer(self, after):
        return self._frame is not None and self._frame.number > after

    def _run(self):
        number = failures = 0
        try:
            while not self._stopping.is_set():
                ok, image = self._read()
                now = time.perf_counter()
                if ok:
                    number, failures = number + 1, 0
                    self._rate.tick(now)
                    with self._changed:
                        self._frame = Frame(image, self._clock(now), number)
                        self.status = "running"
                        self._changed.notify_all()
                    continue
                failures += 1
                if failures >= FAILED_READS_BEFORE_REOPEN:
                    self.status = "lost"
                    self._reopen()
                    failures = 0
                else:
                    self._stopping.wait(0.01)
        finally:
            self._release()

    def _read(self):
        try:
            return self._capture.read()
        except cv2.error:
            return False, None

    def _reopen(self):
        self._release()
        while self._capture is None and not self._stopping.wait(self._retry_s):
            self._capture = self._open()

    def _release(self):
        if self._capture is not None:
            self._capture.release()
            self._capture = None
