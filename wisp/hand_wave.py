"""Notices an open hand waving to the left or right.

There are two ways to wave. Most people flick the wrist: the fingertips swing while
the palm hardly moves, and the hand ends up leaning the way it waved. Bringing it back
ends upright, so the two cannot be confused. Others move the whole hand.

A waving hand is so fast that it blurs, and the camera loses it for up to a third of a
second in the middle of the wave. So a wave is judged by where the hand was before and
after, as long as it was already on its way when it disappeared.
"""

from collections import deque

import numpy as np

STRAIGHT_FINGERS = 3
BRIDGE_S = 0.4  # longest gap to look past
OUT_OF_SIGHT_S = 0.1  # a longer gap than this between two frames means the hand was lost
TOP_SPEED = 16.0  # hand sizes per second. Anything faster is a tracking mistake.
ON_ITS_WAY = 3.5  # speed before a gap that shows a wave had already begun
MOSTLY = 0.35  # share of frames that may look pinched, because blur does that
# A flick, from 20 waves made on request and 950 seconds of normal use
LEANS = 16  # degrees at the end of a flick
TURNS = 10  # degrees turned during it
MOSTLY_FINGERS = 0.6  # the palm moves at most this share of the fingertips' way. Real ones: 0.52.
LEVEL = 0.42  # up or down at most this share of sideways. Turning a hand also lowers its fingertips.
SEEN_BEFORE_S = 0.35  # in view before the flick began. A hand just raised is still swinging upright.
UPRIGHT = 8  # leaning less than this again makes the next flick count
RETURN_S = 1.5  # a wave the other way sooner than this is the hand coming back
AGAIN_S = 0.4  # the rest of the same stroke, or of the way back
BEFORE_S = 0.6  # the hand was already open, and not on its way down, this long before the flick
LOWERED = 0.9  # hand sizes
# Moving the whole hand
CAME_BACK = 0.6  # hand sizes towards the start before the same wave counts again


class WaveDetector:
    def __init__(self, settings):
        self.settings = settings
        self._path = deque()  # time, features, pinched
        self._seen_since = None
        self._last_wave = None  # time, 1 for right or -1 for left
        self._came_back_at = -10.0  # when a movement last was the hand coming back after a wave
        self._farthest = 0.0  # how far the last wave went
        self._came_back = 0.0  # and how far the hand has returned since, in hand sizes
        self._was_upright = True  # at some moment since the last wave
        self._before = deque()  # time, features. Reaches further back than the path.

    def remember(self, last_wave):
        """A hand that waved itself out of the picture comes back with a movement the other way."""
        self._last_wave, self._came_back = last_wave, CAME_BACK

    def update(self, now, f, pinched=False):
        """"left", "right" or None, from the person's point of view. `f` is None without a hand."""
        if f is None:
            return None
        if self._path and not self._is_same_movement(now, f):
            self._path.clear()
            self._seen_since = None
        if self._seen_since is None:
            self._seen_since = now
        self._path.append((now, f, pinched))
        while self._seconds_in_view() > self.settings.wave_ms / 1000:
            self._path.popleft()
        self._before.append((now, f))
        while now - self._before[0][0] > BEFORE_S + self.settings.wave_ms / 1000:
            self._before.popleft()
        self._watch_return(f)
        if len(self._path) < 4:
            return None

        seen = [p[1] for p in self._path]
        if np.mean([s.straight_fingers for s in seen]) < STRAIGHT_FINGERS or np.mean([p[2] for p in self._path]) > MOSTLY:
            return None
        size = np.median([s.scale for s in seen])
        tips = (f.fingertips - seen[0].fingertips) / size
        palm = (f.palm - seen[0].palm) / size
        direction = self._flick(f, seen[0], tips, palm) or self._sweep(palm)
        if not direction:
            return None
        self._path.clear()  # used up, or a movement that does not count now would count a moment later
        if not self._counts(now, direction):
            return None
        self._last_wave = now, direction
        self._came_back, self._farthest = 0.0, direction * f.palm[0]
        self._was_upright = False
        return "right" if direction > 0 else "left"

    def _flick(self, f, first, tips, palm):
        direction = 1 if tips[0] > 0 else -1
        reach = abs(tips[0])
        if (
            reach < self.settings.flick_distance
            or direction * f.lean < LEANS
            or direction * (f.lean - first.lean) < TURNS
            or direction * palm[0] > MOSTLY_FINGERS * reach
            or abs(tips[1]) > LEVEL * reach
            or self._path[0][0] - self._seen_since < SEEN_BEFORE_S
            or not self._was_open()
            or self._was_lowered(f)
        ):
            return 0
        return 0 if self._is_last_direction(direction) and not self._was_upright else direction

    def _was_open(self):
        before = [g.straight_fingers for time, g in self._before if time < self._path[0][0]]
        return not before or np.mean(before) >= STRAIGHT_FINGERS

    def _was_lowered(self, f):
        """A hand that goes down to rest falls over sideways on the way."""
        highest = min(g.fingertips[1] for _, g in self._before)
        return f.fingertips[1] - highest > LOWERED * f.scale

    def _sweep(self, palm):
        across, down = palm
        if abs(across) < self.settings.wave_distance or abs(across) < 2 * abs(down):
            return 0
        direction = 1 if across > 0 else -1
        return 0 if self._is_last_direction(direction) and self._came_back < CAME_BACK else direction

    def _is_last_direction(self, direction):
        return self._last_wave is not None and direction == self._last_wave[1]

    def _counts(self, now, direction):
        """Not if it is the rest of the last wave, or the hand coming back after it."""
        if self._last_wave is None:
            return True
        since = now - self._last_wave[0]
        if self._is_last_direction(direction):
            return since >= AGAIN_S
        if since < RETURN_S or now - self._came_back_at < AGAIN_S:
            self._came_back_at = now
            return False
        return True

    def _watch_return(self, f):
        if self._last_wave is None:
            return
        direction = self._last_wave[1]
        along = direction * f.palm[0]
        self._farthest = max(self._farthest, along)
        self._came_back = max(self._came_back, (self._farthest - along) / f.scale)
        self._was_upright |= direction * f.lean < UPRIGHT

    def _seconds_in_view(self):
        """Length of the path, not counting the time the hand was out of sight."""
        times = [p[0] for p in self._path]
        return sum(min(b - a, OUT_OF_SIGHT_S) for a, b in zip(times, times[1:]))

    def _is_same_movement(self, now, f):
        last_time, last_palm = self._path[-1][0], self._path[-1][1].palm
        gap = now - last_time
        if gap <= 0 or gap > BRIDGE_S:
            return False
        # A blurred hand can look half as large as it is, which makes its jump look twice as fast.
        usual = max(f.scale, np.median([p[1].scale for p in self._path]))
        if np.linalg.norm(f.palm - last_palm) / usual / gap > TOP_SPEED:
            return False
        step = (f.palm - last_palm) / f.scale
        if gap < OUT_OF_SIGHT_S or np.linalg.norm(step) < 0.5:
            return True
        # It jumped while out of sight. Only believe that if it was already heading there.
        if len(self._path) < 3:
            return False
        earlier_time, earlier_palm = self._path[-3][0], self._path[-3][1].palm
        speed = (last_palm[0] - earlier_palm[0]) / f.scale / max(last_time - earlier_time, 1e-3)
        return speed * np.sign(step[0]) > ON_ITS_WAY
