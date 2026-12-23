"""A short guided session that teaches Wisp one person's pinches.

It asks for index and middle finger pinches at different angles, trains on the
first lessons and tests itself on the last two. The result is only used if it is
right more often than judging by distance. Only hand positions are kept, never
pictures, and nothing leaves this computer.
"""

import zipfile
from dataclasses import dataclass
from math import ceil

import cv2
import numpy as np

from wisp.debug import ESC, draw
from wisp.features import INDEX_ABOVE, measure
from wisp.hand_model import HandModel, train
from wisp.window import SmoothDrag

TITLE = "Wisp lesson. Esc stops it."
SAMPLE_FIELDS = ("session", "lesson", "finger", "world", "image")
STILL_PINCHED = 0.45  # a wider gap means the fingers came apart
GOOD_ENOUGH = 0.9
MOST_SESSIONS = 6  # older ones are forgotten, so Wisp can follow changes
FRAMES_PER_VERDICT = 6  # Wisp judges several frames together, so the test does too


@dataclass(frozen=True)
class Lesson:
    finger: str
    advice: str
    is_test: bool = False

    @property
    def title(self):
        return f"Pinch your thumb and {self.finger.upper()} finger"


LESSONS = (
    Lesson("index", "Hold the pinch, palm towards the camera. Move around slowly."),
    Lesson("middle", "Hold the pinch, palm towards the camera. Move around slowly."),
    Lesson("index", "Hold the pinch and turn your hand side-on, then back."),
    Lesson("middle", "Hold the pinch and turn your hand side-on, then back."),
    Lesson("index", "Rest your wrist and bend it up and down, slowly."),
    Lesson("middle", "Rest your wrist and bend it up and down, slowly."),
    Lesson("index", "Hold it the way you would when using the mouse.", is_test=True),
    Lesson("middle", "Hold it the way you would when dragging.", is_test=True),
)


@dataclass(frozen=True)
class Report:
    model: HandModel | None
    model_right: float  # share of the test it got right
    distance_right: float
    message: str


class TeachSession:
    def __init__(self, lessons=LESSONS, frames_each=240, pause_s=3.0, earlier=None):
        """`earlier` holds the samples of previous sessions, from load_samples()."""
        self._earlier = earlier
        self._lessons = lessons
        self._frames_each = frames_each
        self._pause_s = pause_s
        self._started = None  # when the current lesson was announced
        self._now = 0.0
        self._collected = 0
        self._samples = []  # (lesson number, 3D points, picture points, judged by distance)
        self.number = 0

    @property
    def done(self):
        return self.number >= len(self._lessons)

    @property
    def lesson(self):
        return self._lessons[min(self.number, len(self._lessons) - 1)]

    @property
    def heading(self):
        return self.lesson.title

    @property
    def advice(self):
        return self.lesson.advice

    @property
    def status(self):
        step = f"Step {min(self.number + 1, len(self._lessons))} of {len(self._lessons)}. "
        if self.is_waiting:
            return step + f"Starting in {ceil(self.seconds_left)}"
        return step + ("Keep going" if self.progress else "Show the pinch to the camera")

    highlight = False

    @property
    def progress(self):
        return self._collected / self._frames_each

    @property
    def is_waiting(self):
        return self.seconds_left > 0

    @property
    def seconds_left(self):
        return self._pause_s if self._started is None else max(0.0, self._started + self._pause_s - self._now)

    def add(self, now, hand, aspect):
        """Take in one tracking result. Lessons only advance while the pinch can be seen."""
        self._now = now
        if self._started is None:
            self._started = now
        if self.done or self.is_waiting or hand is None or hand.world is None:
            return
        features = measure(hand, aspect)
        if min(features.pinch, features.middle_pinch) > STILL_PINCHED:
            return
        self._samples.append((self.number, hand.world, hand.points, features.which))
        self._collected += 1
        if self._collected >= self._frames_each:
            self.number, self._collected, self._started = self.number + 1, 0, None

    def finish(self):
        """Train, test on the lessons kept aside, and decide whether the model is worth using."""
        world = np.array([s[1] for s in self._samples])
        by_distance = np.array([s[3] for s in self._samples])
        lessons = [self._lessons[s[0]] for s in self._samples]
        is_index = np.array([x.finger == "index" for x in lessons])
        is_test = np.array([x.is_test for x in lessons])

        old_world, old_is_index = np.empty((0, 21, 3)), np.empty(0, bool)
        if self._earlier is not None:
            old_world, old_is_index = self._earlier["world"], self._earlier["finger"] == "index"

        def learn(chosen):
            return train(
                np.concatenate([old_world, world[chosen]]), np.concatenate([old_is_index, is_index[chosen]])
            )

        # Test on this session only. Earlier ones cannot have seen it.
        model = learn(~is_test)
        answer = is_index[is_test]
        model_right = _share_right(model.which(world[is_test]), answer)
        distance_right = _share_right(by_distance[is_test], answer)
        if GOOD_ENOUGH <= distance_right > model_right:
            return Report(
                None, model_right, distance_right,
                "Wisp already tells your fingers apart by distance, better than the lesson could teach it. "
                "It keeps doing that, so nothing was changed.",
            )  # fmt: skip
        if model_right < GOOD_ENOUGH or model_right < distance_right:
            return Report(
                None, model_right, distance_right,
                "That was not clear enough to learn from, so nothing was changed. Please try again, "
                "and check which finger each step asks for.",
            )  # fmt: skip
        # It passed, so let the final version learn from everything.
        return Report(
            learn(np.ones(len(world), bool)), model_right, distance_right,
            "Wisp has learned your hand and will use it from now on.",
        )  # fmt: skip

    def save_samples(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        numbers, world, image, _ = zip(*self._samples)
        data = {
            "session": np.zeros(len(numbers), int),
            "lesson": np.array(numbers),
            "finger": np.array([self._lessons[n].finger for n in numbers]),
            "world": np.array(world),
            "image": np.array(image),
        }
        if self._earlier is not None:
            data["session"] += self._earlier["session"].max() + 1
            data = {name: np.concatenate([self._earlier[name], data[name]]) for name in SAMPLE_FIELDS}
            recent = data["session"] > data["session"].max() - MOST_SESSIONS
            data = {name: values[recent] for name, values in data.items()}
        np.savez_compressed(path, **data)


def load_samples(path):
    """Samples from earlier sessions, or None."""
    try:
        with np.load(path, allow_pickle=False) as d:
            data = {name: d[name] for name in SAMPLE_FIELDS if name in d.files}
            data.setdefault("session", np.zeros(len(data["world"]), int))  # not in the first version
            return data if set(data) == set(SAMPLE_FIELDS) else None
    except (OSError, ValueError, KeyError, EOFError, zipfile.BadZipFile):
        return None


def _share_right(verdicts, is_index):
    """Judge short runs of frames together, the way Wisp judges a pinch."""
    right = []
    for finger in (True, False):
        runs = verdicts[is_index == finger]
        for start in range(0, len(runs) - FRAMES_PER_VERDICT + 1, FRAMES_PER_VERDICT):
            right.append((np.median(runs[start : start + FRAMES_PER_VERDICT]) > INDEX_ABOVE) == finger)
    return float(np.mean(right)) if right else 0.0


def show(pipeline, session):
    """Run the lessons in a window. Returns False if the person stopped early."""
    cv2.namedWindow(TITLE, cv2.WINDOW_AUTOSIZE)
    try:
        cv2.setWindowProperty(TITLE, cv2.WND_PROP_TOPMOST, 1)
        dragging = SmoothDrag(TITLE)  # noqa: F841, must stay alive while the window is open
        while not session.done:
            snap = pipeline.snapshot()
            if snap.frame is not None:
                cv2.imshow(TITLE, draw_lesson(draw(snap.frame.image, snap.result, []), session))
            if cv2.waitKey(15) & 0xFF in (ESC, ord("q")):
                return False
            if cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1 and snap.frame is not None:
                return False
        return True
    finally:
        cv2.destroyAllWindows()


def draw_lesson(picture, session):
    """Write what to do on the picture. Both kinds of teaching session use this."""
    height, width = picture.shape[:2]
    scale = height / 480
    top_panel = picture[: int(112 * scale)]
    top_panel //= 4
    if session.highlight:
        top_panel += np.array([30, 110, 30], np.uint8)
    for text, y, size, weight in (
        (session.heading, 34, 0.8, 2),
        (session.advice, 62, 0.5, 1),
        (session.status, 92, 0.6, 2 if session.highlight else 1),
    ):
        cv2.putText(
            picture, text, (int(14 * scale), int(y * scale)), cv2.FONT_HERSHEY_SIMPLEX, size * scale,
            (255, 255, 255), weight, cv2.LINE_AA,
        )  # fmt: skip
    top = height - int(14 * scale)
    cv2.rectangle(picture, (0, top), (width, height), (60, 60, 60), -1)
    cv2.rectangle(picture, (0, top), (int(width * session.progress), height), (120, 200, 80), -1)
    return picture
