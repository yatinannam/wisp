import ctypes
import time

import pytest

from wisp import power


@pytest.fixture(autouse=True)
def restore():
    yield
    power.allow_background_slowdown(True)


def test_windows_stops_slowing_wisp_down_while_tracking():
    assert power.allow_background_slowdown(False)
    assert power.slowdown_is_blocked()


def test_short_waits_are_short_while_tracking():
    """Windows rounds waits up to 16 ms by default, which makes frames and pointer steps uneven."""
    power.allow_background_slowdown(False)
    waits = []
    for _ in range(20):
        start = time.perf_counter()
        ctypes.windll.kernel32.Sleep(1)
        waits.append(time.perf_counter() - start)
    assert sorted(waits)[10] < 0.006


def test_normal_behaviour_can_be_restored():
    power.allow_background_slowdown(False)
    assert power.allow_background_slowdown(True)
    assert not power.slowdown_is_blocked()
