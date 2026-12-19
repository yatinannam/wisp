import pytest

from wisp import power


@pytest.fixture(autouse=True)
def restore():
    yield
    power.allow_background_slowdown(True)


def test_windows_stops_slowing_wisp_down_while_tracking():
    assert power.allow_background_slowdown(False)
    assert power.slowdown_is_blocked()


def test_normal_behaviour_can_be_restored():
    power.allow_background_slowdown(False)
    assert power.allow_background_slowdown(True)
    assert not power.slowdown_is_blocked()
