"""Decides when a finger is pinched against the thumb.

People rest their fingers at very different distances, and while tapping quickly
they barely open them. So each position is compared with the ones just before it,
not only with fixed limits. docs/GESTURES.md has the measurements behind this.
"""

from collections import deque

RECENT_S = 0.3
# How quickly the typical gap follows a tighter or looser grip. Slowly when looser,
# or fingers that drift apart would never count as open.
TIGHTER, LOOSER = 0.25, 0.03


class Pinch:
    def __init__(self, settings):
        self.settings = settings
        self.closed = True  # unknown, so it has to open once before it can count
        self.known = False
        self.just_closed = False
        self.opened_at = None  # when the fingers began to open, kept after the release
        self._tightest = self._usual = 1.0  # smallest and typical gap in this pinch
        self._above_since = None
        self._recent = deque()  # gaps while open

    @property
    def is_opening(self):
        """The fingers are coming apart, but it is too early to call it a release."""
        return self.closed and self._above_since is not None

    def update(self, now, gap, release_ms=None):
        """Take in one finger gap, in hand sizes.

        Give `release_ms` while this pinch steers something. The fingers must then stay open that long.
        """
        self.just_closed = False
        if not self.known:
            self._wait_for_open_hand(now, gap)
        elif self.closed:
            if self._has_opened(now, gap, release_ms):
                self.closed = False
                self._recent = deque([(now, gap)])
        elif self._has_closed(now, gap):
            self.closed = self.just_closed = True
            self._tightest = self._usual = gap
            self._above_since = self.opened_at = None

    def forget(self):
        """Start over, so the finger has to open properly before it can pinch again."""
        self.closed, self.known = True, False
        self._above_since = None

    def _wait_for_open_hand(self, now, gap):
        # A hand sliding into view can look open for one frame, so ask for a little longer.
        if gap <= self.settings.pinch_open:
            self._above_since = None
        elif self._above_since is None:
            self._above_since = now
        if self._above_since is not None and _ms(now - self._above_since) >= self.settings.open_ms:
            self.closed, self.known, self._above_since = False, True, None
            self._recent = deque([(now, gap)])

    def _has_closed(self, now, gap):
        s = self.settings
        self._recent.append((now, gap))
        while self._recent[0][0] < now - RECENT_S:
            self._recent.popleft()
        fell = max(g for _, g in self._recent) - gap
        # Closing is a quick movement. Without one, only a really tight pinch counts.
        return gap < s.pinch_close and (fell >= s.tap_rise or (gap < s.tight_pinch and fell >= s.tap_rise / 2))

    def _has_opened(self, now, gap, release_ms):
        s = self.settings
        self._tightest = min(self._tightest, gap)
        if gap <= self._usual + s.tap_rise:
            self._usual += (TIGHTER if gap < self._usual else LOOSER) * (gap - self._usual)
            self.opened_at = None
        elif self.opened_at is None:
            self.opened_at = now

        # A loose pinch wobbles while the hand moves, so ask for more and for longer then.
        base, rise = (self._usual, s.move_rise) if release_ms else (self._tightest, s.tap_rise)
        limit = min(max(base + rise, s.pinch_open_min), s.pinch_open)
        if gap <= limit:
            self._above_since = None
            return False
        if self._above_since is None:
            self._above_since = now
        waited = _ms(now - self._above_since)
        if release_ms:
            return waited >= release_ms
        return gap > s.pinch_wide or waited >= s.tap_release_ms


def _ms(seconds):
    return round(seconds * 1000, 3)  # rounding hides floating point dust at exact limits
