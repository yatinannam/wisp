import numpy as np
import pytest

from wisp.config import Settings
from wisp.cursor import CursorMover, Screen, clamp_to_screens
from wisp.filters import OneEuroFilter

FULL_HD = Screen(0, 0, 1920, 1080)
SCALE = 0.3


class Hand:
    """Moves a pretend palm along a path and reports where the pointer goes."""

    def __init__(self, screens=(FULL_HD,), at=(960, 540), fps=30, **settings):
        self.mover = CursorMover(Settings(**settings), list(screens))
        self.step, self.now, self.palm = 1 / fps, 0.0, np.array([0.6, 0.5])
        self.mover.begin(self.now, self.palm, at)

    def move(self, hands, seconds):
        """Move by `hands` (x, y in hand sizes) at a steady speed."""
        start, frames = self.palm, round(seconds / self.step)
        for i in range(1, frames + 1):
            self.now += self.step
            self.palm = start + np.array(hands) * SCALE * i / frames
            where = self.mover.move(self.now, self.palm, SCALE)
        return where

    def rest(self, seconds=0.5):
        return self.move((0, 0), seconds)


def test_filter_smooths_noise_and_settles_on_the_value():
    noise = np.random.default_rng(1).normal(0, 0.002, (300, 2))
    f = OneEuroFilter(min_cutoff=1.0, beta=10.0)
    out = np.array([f(i / 30, np.array([0.5, 0.5]) + n) for i, n in enumerate(noise)])
    assert out[30:].std() < noise.std() / 2
    assert out[30:].mean() == pytest.approx(0.5, abs=0.001)


def test_filter_accepts_two_values_at_the_same_time():
    f = OneEuroFilter(1.0, 10.0)
    f(1.0, np.array([0.0, 0.0]))
    assert np.isfinite(f(1.0, np.array([1.0, 1.0]))).all()


@pytest.mark.parametrize("fps", [15, 30])
def test_a_still_hand_holds_the_pointer_still(fps):
    hand = Hand(fps=fps)
    noise = np.random.default_rng(2).normal(0, 0.002, (fps * 10, 2))
    seen = []
    for n in noise:
        hand.now += hand.step
        seen.append(hand.mover.move(hand.now, hand.palm + n, SCALE))
    assert np.ptp(np.array(seen), axis=0).max() < 2


def test_fast_movement_goes_further_than_slow():
    slow, fast = Hand(), Hand()
    slow.move((0.5, 0), 2.0), fast.move((0.5, 0), 0.12)
    assert (fast.rest()[0] - 960) > 2.5 * (slow.rest()[0] - 960) > 0


def test_one_fast_sweep_crosses_most_of_the_screen():
    hand = Hand(at=(100, 540))
    hand.move((1.0, 0), 0.25)
    assert hand.rest()[0] > 1300


def test_an_easy_hand_movement_crosses_the_screen():
    hand = Hand(at=(0, 540))
    hand.move((1.0, 0), 0.45)  # about 9 cm in under half a second
    assert hand.rest()[0] > 1800


def test_slow_movement_can_hit_a_small_link():
    hand = Hand()
    hand.move((0.04, 0), 0.5)  # about 4 mm of hand movement
    assert 4 <= hand.rest()[0] - 960 <= 16


@pytest.mark.parametrize("seconds", [0.2, 1.5])
def test_out_and_back_returns_to_the_start(seconds):
    hand = Hand()
    hand.move((0.4, 0.2), seconds), hand.rest()
    hand.move((-0.4, -0.2), seconds)
    assert hand.rest() == pytest.approx((960, 540), abs=12)


def test_speed_is_the_same_at_15_and_30_fps():
    results = []
    for fps in (15, 30):
        hand = Hand(fps=fps)
        hand.move((0.5, 0), 0.4)
        results.append(hand.rest()[0] - 960)
    assert results[0] == pytest.approx(results[1], rel=0.2)


def test_pointer_starts_where_it_is_told():
    hand = Hand(at=(1500, 900))
    assert hand.rest(0.1) == (1500, 900)


def test_reversing_at_an_edge_responds_at_once():
    hand = Hand(at=(1900, 540))
    hand.move((2, 0), 0.5)
    assert hand.rest()[0] == 1919
    hand.move((-0.1, 0), 0.3)
    assert hand.rest()[0] < 1910


def test_letting_go_undoes_a_small_slip():
    hand = Hand()
    before = hand.rest(1.0)
    hand.move((0.06, 0.03), 0.07)
    after = hand.mover.end(hand.now)
    assert after == before


def test_letting_go_goes_back_to_where_the_fingers_began_to_open():
    """A slow opening can drag the hand along for longer than the usual rewind."""
    hand = Hand()
    before = hand.rest(1.0)
    opened_at = hand.now
    hand.move((0.1, 0.05), 0.2)
    assert hand.mover.end(hand.now, opened_at) == before


def test_letting_go_while_still_moving_does_not_jump_back():
    """Letting go to reposition the hand is often done on the move."""
    hand = Hand()
    where = hand.move((0.25, 0), 0.6)
    assert hand.mover.end(hand.now, hand.now - 0.1) == where


def test_the_pointer_waits_while_the_fingers_open():
    hand = Hand()
    before = hand.rest(1.0)
    for i in range(1, 6):
        hand.now += hand.step
        hand.mover.wait(hand.now, hand.palm + [0.02 * i, 0], SCALE)
    hand.palm = hand.palm + [0.1, 0]
    assert hand.rest(0.3) == pytest.approx(before, abs=3)


def test_steady_hand_speed_gives_steady_pointer_speed():
    """Noise in the hand position must not make the pointer surge."""
    hand, seen = Hand(at=(100, 540)), []
    noise = np.random.default_rng(5).normal(0, 0.0015, (36, 2))
    for i, n in enumerate(noise, 1):
        hand.now += hand.step
        seen.append(hand.mover.move(hand.now, np.array([0.3 + 0.012 * i, 0.5]) + n, SCALE)[0])
    steps = np.diff(seen)[12:]
    assert steps.std() / steps.mean() < 0.2


def test_letting_go_during_a_flick_does_not_jump_back():
    hand = Hand(at=(300, 540))
    where = hand.move((0.8, 0), 0.25)
    assert hand.mover.end(hand.now) == where


def test_a_hand_that_starts_back_while_the_fingers_open_does_not_pull_the_pointer_back():
    hand = Hand()
    there = hand.move((0.6, 0), 0.3)
    for i in range(1, 4):
        hand.now += hand.step
        where = hand.mover.move(hand.now, hand.palm - np.array([0.05 * i * SCALE, 0]), SCALE, onwards=True)
    assert where[0] >= there[0]


def test_points_are_kept_on_real_screens():
    small_right = Screen(1920, 200, 1280, 720)
    screens = [FULL_HD, small_right]
    assert clamp_to_screens((2500, 500), screens) == (2500, 500)
    assert clamp_to_screens((-50, 2000), screens) == (0, 1079)
    # Above the small screen there is nothing, so go to the nearest real spot.
    assert clamp_to_screens((2500, 50), screens) == (2500, 200)


def test_pointer_crosses_onto_a_second_screen():
    hand = Hand(screens=(FULL_HD, Screen(1920, 0, 1920, 1080)), at=(1800, 540))
    hand.move((0.6, 0), 0.15)
    assert hand.rest()[0] > 1920


def test_a_distant_hand_moves_the_pointer_just_like_a_close_one():
    """The same movement in hand sizes, once with a large hand in the picture and once with a small one."""
    ends = []
    for size in (0.26, 0.15):
        mover = CursorMover(Settings(), [Screen(0, 0, 100000, 1080)])
        mover.begin(0, np.array([0.5, 0.5]), (50000, 500))
        path = [mover.move(i / 30, np.array([0.5 + size * 0.1 * i, 0.5]), size)[0] for i in range(1, 13)]
        ends.append(np.array(path) - 50000)
    assert np.abs(ends[0] - ends[1]).max() <= 3
