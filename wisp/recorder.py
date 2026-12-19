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

    def save(self, path):
        results = list(self._results)
        start = results[0].captured_at if results else 0
        data = {
            "version": 1,
            "aspect": round(results[0].aspect, 5) if results else None,
            "frames": [
                {
                    "t": round(r.captured_at - start, 5),
                    "hands": [
                        {
                            "side": h.handedness,
                            "score": round(float(h.score), 3),
                            "points": [[round(float(v), 5) for v in p] for p in h.points],
                        }
                        for h in r.hands
                    ],
                }
                for r in results
            ],
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, separators=(",", ":")), "utf-8")


def load(path):
    data = json.loads(path.read_text("utf-8"))
    return [
        TrackResult(
            frame_number=i,
            captured_at=frame["t"],
            finished_at=frame["t"],
            hands=tuple(
                Hand(np.array(h["points"], np.float32), h["side"], h["score"]) for h in frame["hands"]
            ),
            aspect=data["aspect"],
        )
        for i, frame in enumerate(data["frames"], 1)
    ]
