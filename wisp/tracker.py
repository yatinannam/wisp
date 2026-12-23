"""Finds the hands in each frame with MediaPipe."""

import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from wisp._unused import skip_unused_modules

os.environ.setdefault("GLOG_minloglevel", "2")
skip_unused_modules()

import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from wisp import statistics_block

MODEL = Path(__file__).parent / "models" / "hand_landmarker.task"
THREADS = 2  # 13 ms a frame instead of 20, for 1% more CPU. Three are slower again.


@dataclass(frozen=True)
class Hand:
    points: np.ndarray  # 21 rows of x, y, z. x and y run from 0 to 1 across the frame.
    handedness: str
    score: float
    world: np.ndarray | None = None  # the same points in 3D, in metres around the hand's own centre


@dataclass(frozen=True)
class TrackResult:
    frame_number: int
    captured_at: float
    finished_at: float
    hands: tuple[Hand, ...]
    aspect: float  # frame width divided by height


def hands_from_result(result):
    def array(points):
        return np.array([(p.x, p.y, p.z) for p in points], np.float32)

    return tuple(
        Hand(array(points), side[0].category_name, side[0].score, array(world))
        for points, side, world in zip(result.hand_landmarks, result.handedness, result.hand_world_landmarks)
    )


class Tracker:
    """Takes frames with submit() and calls `on_result` from another thread."""

    def __init__(self, on_result):
        self._on_result = on_result
        self._waiting = {}  # MediaPipe timestamp -> frame details
        self._last_ms = -1
        self._lock = threading.Lock()
        statistics_block.block()  # before MediaPipe does anything
        self._landmarker = vision.HandLandmarker.create_from_options(
            vision.HandLandmarkerOptions(
                # Read here because MediaPipe cannot open some non-English paths.
                base_options=BaseOptions(model_asset_buffer=MODEL.read_bytes(), cpu_num_threads=THREADS),
                running_mode=vision.RunningMode.LIVE_STREAM,
                num_hands=2,
                result_callback=self._finished,
            )
        )

    def submit(self, frame):
        with self._lock:
            if self._landmarker is None:
                return
            # MediaPipe needs every timestamp to be later than the one before.
            self._last_ms = max(self._last_ms + 1, int(frame.captured_at * 1000))
            height, width = frame.image.shape[:2]
            self._waiting[self._last_ms] = (frame.number, frame.captured_at, width / height)
            rgb = cv2.cvtColor(frame.image, cv2.COLOR_BGR2RGB)
            self._landmarker.detect_async(
                mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), self._last_ms
            )

    def close(self):
        with self._lock:
            landmarker, self._landmarker = self._landmarker, None
        if landmarker is not None:
            landmarker.close()

    def _finished(self, result, _image, timestamp_ms):
        number, captured_at, aspect = self._waiting.pop(timestamp_ms)
        # Anything older was dropped by MediaPipe and will never finish.
        for old in [ms for ms in list(self._waiting) if ms < timestamp_ms]:
            self._waiting.pop(old, None)
        self._on_result(
            TrackResult(number, captured_at, time.perf_counter(), hands_from_result(result), aspect)
        )
