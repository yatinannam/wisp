"""Records hand landmarks for tuning and tests. Numbers only, never pictures."""

import json
import re

import numpy as np

from wisp.config import settings_path
from wisp.tracker import Hand, TrackResult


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
