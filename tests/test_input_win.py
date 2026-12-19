import numpy as np
import pytest

from wisp.input_win import Mouse, button_flags, to_absolute


@pytest.mark.parametrize(("start", "size"), [(0, 1920), (0, 1080), (-1920, 4480), (0, 7680), (-300, 1237)])
def test_every_pixel_survives_conversion(start, size):
    pixels = np.arange(start, start + size)
    units = np.array([to_absolute(int(p), start, size) for p in pixels])
    assert units.min() >= 0 and units.max() <= 65535
    # How Windows turns the units back into pixels.
    assert np.array_equal(start + (units * size >> 16), pixels)


def test_buttons_follow_the_swap_setting():
    """Left-handed people can swap the buttons in Windows, which also swaps injected ones."""
    normal, swapped = button_flags(swapped=False), button_flags(swapped=True)
    assert (normal.left_down, normal.left_up) == (0x02, 0x04)
    assert (normal.right_down, normal.right_up) == (0x08, 0x10)
    assert (swapped.left_down, swapped.left_up) == (normal.right_down, normal.right_up)
    assert (swapped.right_down, swapped.right_up) == (normal.left_down, normal.left_up)


@pytest.fixture
def sent(monkeypatch):
    flags = []
    monkeypatch.setattr(Mouse, "_send", lambda self, f, dx=0, dy=0: flags.append(f))
    monkeypatch.setattr("wisp.input_win.buttons_are_swapped", lambda: False)
    return flags


def test_release_all_only_releases_what_wisp_pressed(sent):
    mouse = Mouse()
    mouse.release_all()
    assert sent == []
    mouse.left_down()
    mouse.release_all()
    mouse.release_all()
    assert sent == [0x02, 0x04]


def test_clicks_are_complete_presses(sent):
    Mouse().right_click()
    assert sent == [0x08, 0x10]
    sent.clear()
    Mouse().click()
    assert sent == [0x02, 0x04]
    sent.clear()
    Mouse().double_click()
    assert sent == [0x02, 0x04] * 2
