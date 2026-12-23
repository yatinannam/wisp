"""A short guided session that fits wave detection to the person.

It asks for waves in each direction, with each hand Wisp listens to, then replays them to find the
highest limit that still notices them. A higher limit means fewer accidents.
"""

from dataclasses import dataclass, replace
from math import ceil

import numpy as np

from wisp.config import Settings
from wisp.control import Controller, DryMouse, measure_hands
from wisp.cursor import Screen
from wisp.recorder import Recorder

CUE_S = 1.2  # time to make one wave
BACK_S = 1.6  # time to bring the hand back
LATE_S = 0.8  # a wave started at the last moment still counts
STRENGTHS = np.arange(0.7, 1.35, 0.1)  # how big a wave must be, compared with the defaults
SHORTEST_SWEEP = 1.05  # normal use moved the whole hand up to 1.04 hand sizes


@dataclass(frozen=True)
class Wave:
    hand: str
    direction: str


WAVES = tuple(Wave(hand, direction) for hand in ("right", "left") for direction in ("left", "right"))


@dataclass(frozen=True)
class Report:
    rows: list  # (description, waves found, waves asked for)
    wrong: int  # waves noticed the wrong way round, or when none was asked for
    settings: object


class WaveSession:
    def __init__(self, settings, reps=5, ready_s=3.0):
        self._settings = settings
        self._waves = [w for w in WAVES if settings.hand in ("either", w.hand)]  # Wisp ignores the other hand
        self._reps = reps
        self._ready_s = ready_s
        self._lesson_s = ready_s + reps * (CUE_S + BACK_S)
        self._began = None
        self._elapsed = 0.0
        self._results = []
        self._seen = []  # the hands in each result, measured once for all replays
        self._recorder = Recorder()

    # What the window shows

    @property
    def done(self):
        return self._elapsed >= self._lesson_s * len(self._waves)

    @property
    def number(self):
        return min(int(self._elapsed / self._lesson_s), len(self._waves) - 1)

    @property
    def lesson(self):
        return self._waves[self.number]

    @property
    def cue(self):
        """Which wave is being asked for right now, as (lesson, repetition), or None."""
        into = self._elapsed - self.number * self._lesson_s - self._ready_s
        rep = int(into // (CUE_S + BACK_S))
        is_on = into >= 0 and rep < self._reps and into - rep * (CUE_S + BACK_S) < CUE_S
        return (self.number, rep) if is_on and not self.done else None

    @property
    def highlight(self):
        return self.cue is not None

    @property
    def progress(self):
        return min(1.0, self._elapsed / (self._lesson_s * len(self._waves)))

    @property
    def heading(self):
        return f"{self.lesson.hand.upper()} hand: wave to the {self.lesson.direction.upper()}"

    @property
    def advice(self):
        return "Wave the way you like. Bring your hand back when the bar is dark."

    @property
    def status(self):
        into = self._elapsed - self.number * self._lesson_s
        if into < self._ready_s:
            return f"Part {self.number + 1} of {len(self._waves)}. Starting in {ceil(self._ready_s - into)}"
        return f"Wave {self.lesson.direction.upper()} NOW" if self.cue else "Bring your hand back"

    # Collecting and learning

    def add(self, result):
        if self._began is None:
            self._began = result.captured_at
        if self.done:
            return
        self._elapsed = result.captured_at - self._began
        self._results.append(result)
        self._recorder.add(result)

    def finish(self):
        self._seen = [measure_hands(result) for result in self._results]
        best, best_score = None, None
        for strength in STRENGTHS:
            flick = round(Settings.flick_distance * float(strength), 2)
            sweep = round(max(SHORTEST_SWEEP, Settings.wave_distance * float(strength)), 2)
            report = self._try(replace(self._settings, flick_distance=flick, wave_distance=sweep))
            found = sum(row[1] for row in report.rows)
            score = found - 2 * report.wrong
            if best is None or score >= best_score:  # between equals, the higher limit is safer
                best, best_score = report, score
        if sum(row[1] for row in best.rows) == 0:
            return replace(best, settings=self._settings)
        return best

    def save(self, path):
        cues = [
            {"hand": w.hand, "direction": w.direction, "start": round(self._cue_start(i, r), 3), "seconds": CUE_S}
            for i, w in enumerate(self._waves)
            for r in range(self._reps)
        ]
        self._recorder.save(path, cues=cues)

    def _cue_start(self, lesson, rep):
        return lesson * self._lesson_s + self._ready_s + rep * (CUE_S + BACK_S)

    def _try(self, settings):
        """Replay the session with these settings and compare with what was asked."""
        mouse = DryMouse()
        controller = Controller(replace(settings, waves=True, wave_left="next", pause=False, pointer="pinch"), mouse, [Screen(0, 0, 1920, 1080)])
        noticed = []
        for result, seen in zip(self._results, self._seen):
            before = len(mouse.events)
            controller.handle(result, seen)
            for event in mouse.events[before:]:
                if event.endswith("desktop"):
                    direction = "left" if event.startswith("next") else "right"
                    noticed.append((result.captured_at - self._began, direction))
        controller.stop()

        rows, matched = [], set()
        for i, wave in enumerate(self._waves):
            found = 0
            for rep in range(self._reps):
                start = self._cue_start(i, rep)
                hit = next(
                    (n for n, (t, d) in enumerate(noticed) if start <= t <= start + CUE_S + LATE_S and d == wave.direction),
                    None,
                )  # fmt: skip
                if hit is not None:
                    matched.add(hit)
                    found += 1
            rows.append((f"{wave.hand.title()} hand, {wave.direction}", found, self._reps))
        return Report(rows, len(noticed) - len(matched), settings)
