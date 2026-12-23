"""Records hand landmarks for tuning and tests. Numbers only, never pictures."""

import json
import re
import threading
from collections import deque

import numpy as np

from wisp.config import settings_path
from wisp.tracker import Hand, TrackResult


SAMPLES = "hand_samples.npz"  # from the finger lesson, so that the next one can add to them


def recording_path(name):
    if not re.fullmatch(r"[\w-]+", name):
        raise ValueError("A recording name can only use letters, numbers, - and _.")
    return settings_path().parent / "recordings" / f"{name}.json"


class Recorder:
    def __init__(self):
        self._results = []

    def add(self, result):
        self._results.append(result)

    def save(self, path, **extra):
        """`extra` is stored alongside, for example when the person was asked to do something."""
        results = list(self._results)
        start = results[0].captured_at if results else 0
        data = {
            **extra,
            "version": 1,
            "aspect": round(results[0].aspect, 5) if results else None,
            "frames": [
                {
                    "t": round(r.captured_at - start, 5),
                    "hands": [
                        {
                            "side": h.handedness,
                            "score": round(float(h.score), 3),
                            "points": _rounded(h.points),
                            "world": None if h.world is None else _rounded(h.world),
                        }
                        for h in r.hands
                    ],
                }
                for r in results
            ],
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, separators=(",", ":")), "utf-8")


class LastSeconds:
    """The last seconds of hand positions and what Wisp did, only in memory until someone says it was wrong."""

    def __init__(self, seconds=20):
        self._seconds = seconds
        self._results, self._did = deque(), deque()
        self._lock = threading.Lock()

    def add(self, result):
        with self._lock:
            self._results.append(result)
            for old, time_of in ((self._results, lambda r: r.captured_at), (self._did, lambda d: d[0])):
                while old and time_of(old[0]) < result.captured_at - self._seconds:
                    old.popleft()

    def note(self, now, what):
        with self._lock:
            self._did.append((now, what))

    def save(self, path, **extra):
        """False if no hand was seen, so there is nothing to save."""
        with self._lock:
            recorder, did = Recorder(), list(self._did)
            recorder._results = list(self._results)
        if not any(r.hands for r in recorder._results):
            return False
        start = recorder._results[0].captured_at
        recorder.save(path, did=[{"t": round(t - start, 3), "what": what} for t, what in did], **extra)
        return True


def saved_recordings():
    """The files with hand positions on this computer. What Wisp learned from them is not one."""
    folder = settings_path().parent
    return [*sorted((folder / "recordings").glob("*.json")), *folder.glob(SAMPLES)]


def _rounded(points):
    return [[round(float(v), 5) for v in p] for p in points]


def _array(points):
    return None if points is None else np.array(points, np.float32)


def load(path):
    data = json.loads(path.read_text("utf-8"))
    return [
        TrackResult(
            frame_number=i,
            captured_at=frame["t"],
            finished_at=frame["t"],
            hands=tuple(
                Hand(_array(h["points"]), h["side"], h["score"], _array(h.get("world"))) for h in frame["hands"]
            ),
            aspect=data["aspect"],
        )
        for i, frame in enumerate(data["frames"], 1)
    ]
