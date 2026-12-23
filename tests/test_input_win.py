import time

import numpy as np
import pytest

from wisp.input_win import DoubleClickTime, Mouse, button_flags, configured_double_click_ms, to_absolute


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
    monkeypatch.setattr("wisp.input_win.main_button_is_pressed", lambda: False)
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


def test_scrolling_uses_the_wheel(monkeypatch):
    sent = []
    monkeypatch.setattr(Mouse, "_send", lambda self, flags, dx=0, dy=0, data=0: sent.append((flags, data)))
    Mouse().scroll(0, 30)
    Mouse().scroll(-12, 0)
    Mouse().scroll(0, 0)
    assert sent == [(0x0800, 30), (0x1000, -12)]


def test_clicks_are_complete_presses(sent):
    Mouse().right_click()
    assert sent == [0x08, 0x10]
    sent.clear()
    Mouse().click()
    assert sent == [0x02, 0x04]


@pytest.fixture
def windows_limit(monkeypatch):
    """Pretends to be Windows, so tests do not change the real setting."""
    calls = []
    monkeypatch.setattr("wisp.input_win._set_double_click_ms", calls.append)
    monkeypatch.setattr("wisp.input_win.configured_double_click_ms", lambda: 500)
    return calls


def test_the_double_click_limit_is_raised_and_put_back(windows_limit):
    with DoubleClickTime(800):
        assert windows_limit == [800]
    assert windows_limit == [800, 500]


def test_the_double_click_limit_is_put_back_after_an_error(windows_limit):
    with pytest.raises(RuntimeError), DoubleClickTime(800):
        raise RuntimeError
    assert windows_limit[-1] == 500


def test_a_longer_limit_chosen_by_the_person_is_kept(windows_limit):
    with DoubleClickTime(400):
        pass
    assert windows_limit == []


def test_the_configured_limit_can_be_read():
    assert 100 <= configured_double_click_ms() <= 5000


def test_switching_desktops_presses_and_releases_every_key(monkeypatch):
    keys = []
    monkeypatch.setattr(Mouse, "_send_keys", lambda self, events: keys.extend(events))
    Mouse().switch_desktop(forward=True)
    pressed = [k for k, down in keys if down]
    assert pressed == [0x11, 0x5B, 0x27]  # Ctrl, Windows, right arrow
    assert [k for k, down in keys if not down] == pressed[::-1]
    keys.clear()
    Mouse().switch_desktop(forward=False)
    assert (0x25, True) in keys


def test_a_release_that_windows_refused_is_tried_again(monkeypatch):
    """Windows ignores Wisp during a UAC prompt, on the lock screen and in administrator windows."""
    sent, refusing, pressed = [], [True], [False]

    def send(self, flags, dx=0, dy=0, data=0):
        sent.append(flags)
        if flags == 0x02:
            pressed[0] = True
        elif flags == 0x04 and not refusing[0]:
            pressed[0] = False

    monkeypatch.setattr(Mouse, "_send", send)
    monkeypatch.setattr("wisp.input_win.buttons_are_swapped", lambda: False)
    monkeypatch.setattr("wisp.input_win.main_button_is_pressed", lambda: pressed[0])
    monkeypatch.setattr("wisp.input_win.RETRY_S", 0.005)
    mouse = Mouse()
    mouse.left_down()
    mouse.left_up()
    assert pressed[0] and not mouse.left_is_down
    refusing[0] = False
    end = time.monotonic() + 2
    while pressed[0] and time.monotonic() < end:
        time.sleep(0.005)
    assert not pressed[0]
    time.sleep(0.03)
    count = len(sent)
    time.sleep(0.03)
    assert len(sent) == count  # it stops once the button is up


def test_pressing_again_ends_the_retries(monkeypatch):
    sent = []
    monkeypatch.setattr(Mouse, "_send", lambda self, f, dx=0, dy=0, data=0: sent.append(f))
    monkeypatch.setattr("wisp.input_win.buttons_are_swapped", lambda: False)
    monkeypatch.setattr("wisp.input_win.main_button_is_pressed", lambda: True)
    monkeypatch.setattr("wisp.input_win.RETRY_S", 0.03)
    mouse = Mouse()
    mouse.left_down()
    mouse.left_up()
    mouse.left_down()  # a new drag must not be dropped by the old release
    time.sleep(0.1)
    assert sent == [0x02, 0x04, 0x02] and mouse.left_is_down
