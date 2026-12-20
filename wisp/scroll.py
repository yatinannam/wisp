"""Turns a held two-finger pose into wheel movement.

It works like a joystick: the further the fingers are from where they started, the
faster the page moves. Going back to the start stops it, so a small hand movement is
enough for a long page.
"""

NOTCH = 120  # wheel units in one click of a real wheel
SMALLEST_STEP = 12  # some programs ignore very small steps
LONGEST_FRAME_S = 0.1  # after a gap in the results, do not catch up
SIDEWAYS = 1.5  # sideways must be this many times further than up or down


class Scroller:
    def __init__(self, settings):
        self.settings = settings
        self._last = None
        self._left_over = [0.0, 0.0]  # units too small to send yet, across and up

    def stop(self):
        self._last, self._left_over = None, [0.0, 0.0]

    def update(self, now, offset):
        """Wheel units to send now, across and up. `offset` is in hand sizes from the start point."""
        seconds = 0.0 if self._last is None else min(now - self._last, LONGEST_FRAME_S)
        self._last = now
        across, up = offset
        sideways = abs(across) > SIDEWAYS * abs(up)
        speeds = (self._speed(across) if sideways else 0.0, 0.0 if sideways else self._speed(up))
        steps = []
        for axis, speed in enumerate(speeds):
            total = self._left_over[axis] + speed * NOTCH * seconds if speed else 0.0
            step = int(total) if abs(total) >= SMALLEST_STEP else 0
            self._left_over[axis] = total - step
            steps.append(step)
        return tuple(steps)

    def _speed(self, offset):
        """Notches per second."""
        s = self.settings
        beyond = max(0.0, abs(offset) - s.scroll_dead_zone)
        return (1 if offset > 0 else -1) * min(beyond * s.scroll_speed, s.scroll_max)
