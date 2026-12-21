"""A guided setup of about a minute that fits Wisp to a new person and their room.

1. Find a good spot: a hand the camera sees well, in enough light.
2. Pinch and let go when asked, with each finger. Shows whether Wisp notices these
   pinches, and loosens the pinch limit for fingers that do not close tightly.
3. Sweep the pinched hand left and right as far as is comfortable. Sets the pointer
   speed, so that one relaxed sweep crosses the screen.

Only hand positions are kept, never pictures.
"""

from dataclasses import dataclass, replace

import numpy as np

from wisp.control import Controller, DryMouse, measure_hands
from wisp.cursor import Screen
from wisp.recorder import Recorder

GOOD_FOR_S, SPOT_LONGEST_S = 1.5, 15.0
SMALLEST, LARGEST = 0.12, 0.40  # hand size in frame heights that the camera sees well
DARK_BELOW = 70  # average brightness of the picture, of 255
READY_S, CUE_S, REST_S = 2.5, 1.2, 1.3
PINCHES = ("index",) * 5 + ("middle",) * 3
LATE_S = 0.6  # a tap that ends a little after the cue still counts
LIMITS = (0.25, 0.28, 0.31, 0.34)  # pinch_close to try. Tight pinches measured 0.09 to 0.14.
REACH_S = 9.0
PINCHED_BELOW = 0.35
# One relaxed sweep at about a hand size a second should cross the screen. At that speed
# the gain is about 0.9 screen heights per hand size, and a screen is 1.78 heights wide.
SWEEP = 1.78 / 0.9
SPEEDS = (0.5, 2.0)
SHORTEST_REACH = 0.4  # a sweep shorter than this was not really done

STEPS = ("spot", "pinch", "reach")


@dataclass(frozen=True)
class Report:
    rows: list  # (what, verdict), to show the person
    settings: object


class SetupSession:
    def __init__(self, settings):
        self._settings = settings
        self._began = self._now = None
        self._step_began = 0.0
        self.step = "spot"
        self._good_since = None
        self._results, self._sizes, self._light = [], [], []
        self._recorder = Recorder()

    # What the window shows

    @property
    def done(self):
        return self.step == "done"

    @property
    def elapsed(self):
        return 0.0 if self._began is None else self._now - self._began

    @property
    def _in_step(self):
        return self.elapsed - self._step_began

    @property
    def cue_number(self):
        into = self._in_step - READY_S
        return min(int(into // (CUE_S + REST_S)), len(PINCHES) - 1) if into >= 0 else 0

    @property
    def cue_age(self):
        """Seconds since the current pinch was asked for, or None between them."""
        if self.step != "pinch":
            return None
        into = self._in_step - READY_S
        if into < 0 or into >= len(PINCHES) * (CUE_S + REST_S):
            return None
        age = into % (CUE_S + REST_S)
        return age if age < CUE_S else None

    @property
    def highlight(self):
        return self.cue_age is not None or (self.step == "reach" and self._in_step >= READY_S)

    @property
    def progress(self):
        if self.done:
            return 1.0
        part = STEPS.index(self.step)
        length = {"spot": SPOT_LONGEST_S, "pinch": _pinch_s(), "reach": READY_S + REACH_S}[self.step]
        return (part + min(self._in_step / length, 1)) / len(STEPS)

    @property
    def heading(self):
        return {
            "spot": "Find a good spot",
            "pinch": "Pinch and let go when the bar turns green",
            "reach": "Sweep left and right",
        }.get(self.step, "Done")

    @property
    def advice(self):
        return {
            "spot": "Hold up an open hand where you would use Wisp, with your palm to the camera.",
            "pinch": "Touch your thumb to the finger it says, then let go. Like a click.",
            "reach": "Keep thumb and index finger together. Go as far as is comfortable, slowly.",
        }.get(self.step, "")

    @property
    def status(self):
        if self.step == "spot":
            return self._spot_advice() or "Good. Hold still."
        if self.step == "pinch":
            if self._in_step < READY_S:
                return f"Step 2 of 3. Starting in {int(READY_S - self._in_step) + 1}"
            finger = PINCHES[self.cue_number]
            if self.cue_age is not None:
                return f"{self.cue_number + 1} of {len(PINCHES)}: thumb and {finger.upper()} finger NOW"
            return "Let go"
        if self.step == "reach":
            if self._in_step < READY_S:
                return f"Step 3 of 3. Starting in {int(READY_S - self._in_step) + 1}"
            return f"Keep sweeping, {int(READY_S + REACH_S - self._in_step) + 1} seconds"
        return ""

    # Collecting

    def add(self, result, brightness=None):
        """Take in one tracking result, and how bright the picture was, if that was measured."""
        if self._began is None:
            self._began = result.captured_at
        self._now = result.captured_at
        if self.done:
            return
        self._results.append((result, self.step))
        self._recorder.add(result)
        if brightness is not None:
            self._light.append(brightness)
        seen = measure_hands(result)
        if seen:
            self._sizes.append((self._now, seen[0][0].scale))
        self._advance(bool(seen))

    def _advance(self, hand_seen):
        if self.step == "spot":
            good = hand_seen and self._spot_advice() is None
            self._good_since = (self._good_since or self._now) if good else None
            if (self._good_since and self._now - self._good_since >= GOOD_FOR_S) or self._in_step >= SPOT_LONGEST_S:
                self._next("pinch")
        elif self.step == "pinch" and self._in_step >= _pinch_s():
            self._next("reach")
        elif self.step == "reach" and self._in_step >= READY_S + REACH_S:
            self._next("done")

    def _next(self, step):
        self.step, self._step_began = step, self.elapsed

    def _spot_advice(self, sizes=None):
        recent = sizes if sizes is not None else [s for t, s in self._sizes if t > self._now - 1]
        if not recent:
            return "Hold up a hand"
        size = float(np.median(recent))
        if size < SMALLEST:
            return "Come a little closer to the camera"
        if size > LARGEST:
            return "Move back a little"
        if self._light and np.median(self._light[-5:]) < DARK_BELOW:
            return "More light on your hand would help"
        return None

    # Learning

    def finish(self):
        settings = replace(self._settings, set_up=True)
        found, limit = self._best_limit()
        if found:
            settings = replace(settings, pinch_close=limit, pinch_open=max(settings.pinch_open, round(limit + 0.1, 2)))
        reach = self._reach()
        if reach >= SHORTEST_REACH:
            settings = replace(settings, speed=round(float(np.clip(SWEEP / reach, *SPEEDS)), 2))
        sizes = [s for _, s in self._sizes]
        light = float(np.median(self._light)) if self._light else None
        rows = [
            ("Distance", "good" if sizes and self._spot_advice(sizes) in (None, "More light on your hand would help")
             else (self._spot_advice(sizes) or "Hold up a hand").lower().replace("hold up a hand", "no hand was seen")),
            ("Light", "not measured" if light is None else "good" if light >= DARK_BELOW else "more light would help"),
            ("Pinches", f"{found} of {len(PINCHES)} noticed"),
            ("Pointer speed", f"{settings.speed:.2f}" + ("" if reach >= SHORTEST_REACH else ", no sweep was seen")),
        ]  # fmt: skip
        return Report(rows, settings)

    def save(self, path):
        self._recorder.save(path, cues=[{"finger": f, "start": round(self._cue_start(i), 3)} for i, f in enumerate(PINCHES)])

    def _cue_start(self, number):
        begins = next(t for (r, step), t in zip(self._results, self._times()) if step == "pinch")
        return begins + READY_S + number * (CUE_S + REST_S)

    def _times(self):
        return [r.captured_at - self._began for r, _ in self._results]

    def _best_limit(self):
        """The tightest pinch limit that notices the most pinches without inventing others."""
        pinching = [(r, t) for (r, step), t in zip(self._results, self._times()) if step == "pinch"]
        if not pinching:
            return 0, self._settings.pinch_close
        best = None
        for limit in LIMITS:
            found, extra = self._try(pinching, limit)
            score = found - 2 * extra
            if best is None or score > best[0]:
                best = score, found, limit
        return best[1], best[2]

    def _try(self, pinching, limit):
        s = self._settings
        settings = replace(s, pinch_close=limit, pinch_open=max(s.pinch_open, limit + 0.1), waves=False, pause=False)
        mouse, noticed = DryMouse(), []
        controller = Controller(settings, mouse, [Screen(0, 0, 1920, 1080)])
        for result, t in pinching:
            before = len(mouse.events)
            controller.handle(result)
            noticed += [(t, e) for e in mouse.events[before:] if e in ("click", "right-click")]
        controller.stop()
        found, used = 0, set()
        for number, finger in enumerate(PINCHES):
            start = self._cue_start(number)
            wanted = "click" if finger == "index" else "right-click"
            hit = next((i for i, (t, e) in enumerate(noticed) if start <= t <= start + CUE_S + LATE_S and e == wanted and i not in used), None)
            if hit is not None:
                used.add(hit)
                found += 1
        return found, len(noticed) - len(used)

    def _reach(self):
        """How far the pinched hand swept across, in hand sizes."""
        across = []
        for result, step in self._results:
            seen = measure_hands(result) if step == "reach" else None
            if seen and min(seen[0][0].pinch, seen[0][0].middle_pinch) < PINCHED_BELOW:
                features = seen[0][0]
                across.append((features.index_grip[0], features.scale))
        if len(across) < 10:
            return 0.0
        x, size = np.array(across).T
        return float((np.percentile(x, 95) - np.percentile(x, 5)) / np.median(size))


def _pinch_s():
    return READY_S + len(PINCHES) * (CUE_S + REST_S)
