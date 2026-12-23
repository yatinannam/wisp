"""These use real Windows messages, with a hidden window and a key combination nobody has."""

import threading
import time

import numpy as np
import pytest

from wisp.gestures import State
from wisp.overlay import CLICK_THROUGH, NEVER_ACTIVE, Overlay
from wisp.pictures import icon, pointer_mark
from wisp.tray import FROM_ICON, HOTKEY, LEFT_CLICK, QUIT_YOURSELF, SHOW_YOURSELF, SingleInstance, Tray, parse_hotkey
from wisp.winapi import user32

RARE_HOTKEY = "Ctrl+Alt+Shift+F23"


@pytest.mark.parametrize(
    ("text", "modifiers", "key"),
    [("Ctrl+Alt+H", 3, 0x48), ("ctrl + shift + f5", 6, 0x74), ("Win+Alt+9", 9, 0x39), ("Alt+F24", 1, 0x87), ("F9", 0, 0x78)],
)
def test_hotkeys_are_understood(text, modifiers, key):
    assert parse_hotkey(text) == (modifiers, key)


@pytest.mark.parametrize("text", ["", "H", "F25", "Ctrl", "Ctrl+", "Ctrl+Alt", "Hyper+H", "Ctrl+Alt+Escape", "Alt+F25", "Ctrl+\u00e4"])
def test_hotkeys_that_cannot_work_are_refused(text):
    with pytest.raises(ValueError):
        parse_hotkey(text)


@pytest.fixture
def tray():
    calls = []
    made = Tray(
        menu=lambda: [], on_click=lambda: calls.append("click"), on_hotkey=lambda: calls.append("hotkey"),
        on_show=lambda: calls.append("show"), on_quit=lambda: calls.append("quit"), hotkey=RARE_HOTKEY,
    )  # fmt: skip
    made.start()
    yield made, calls
    made.stop()


def wait(condition):
    end = time.monotonic() + 2
    while not condition() and time.monotonic() < end:
        time.sleep(0.005)
    assert condition()


def test_the_tray_passes_on_what_happens(tray):
    made, calls = tray
    assert made.hotkey_problem is None
    made.show(icon(32, "on"), "Wisp is on")
    for message, lparam, expected in ((HOTKEY, 0, "hotkey"), (FROM_ICON, LEFT_CLICK, "click"), (SHOW_YOURSELF, 0, "show"), (QUIT_YOURSELF, 0, "quit")):
        user32.PostMessageW(made._window, message, 0, lparam)
        wait(lambda: expected in calls)


def test_a_hotkey_in_use_is_reported_and_can_be_changed(tray):
    first, _ = tray
    second = Tray(lambda: [], print, print, print, print, RARE_HOTKEY)
    second.start()
    try:
        assert "already uses" in second.hotkey_problem
        second.use_hotkey("Ctrl+Alt+Shift+F22")
        assert second.hotkey_problem is None
        second.use_hotkey("nonsense")
        assert "nonsense" in second.hotkey_problem
    finally:
        second.stop()


def test_stopping_leaves_nothing_behind(tray):
    made, _ = tray
    made.stop()
    assert not any(t.name == "wisp-tray" for t in threading.enumerate())


def test_only_one_wisp_at_a_time():
    first, second = SingleInstance("WispTest"), SingleInstance("WispTest")
    assert first.is_first and not second.is_first
    first.close()
    second.close()
    third = SingleInstance("WispTest")
    assert third.is_first
    third.close()


# The pictures


@pytest.mark.parametrize("status", ["on", "starting", "paused", "off"])
@pytest.mark.parametrize("size", [16, 32, 256])
def test_icons_have_smooth_edges_and_clear_corners(size, status):
    picture = icon(size, status)
    assert picture.shape == (size, size, 4) and picture.dtype == np.uint8
    assert picture[0, 0, 3] == 0
    assert ((picture[:, :, 3] > 0) & (picture[:, :, 3] < 255)).any()


def test_every_state_looks_different():
    states = (State.HOVER, State.PRESSED, State.MOVE, State.SCROLL, State.DRAG, State.PAUSED)
    shapes = [pointer_mark(s, None, 2.0) for s in states]
    for i, a in enumerate(shapes):
        assert all((a != b).any() for b in shapes[i + 1 :])
    # Not by colour alone: moving, scrolling, dragging and pausing differ in outline too.
    outlines = [s[:, :, 3] > 128 for s in shapes[2:]]
    for i, a in enumerate(outlines):
        assert all((a != b).sum() > 20 for b in outlines[i + 1 :])


@pytest.mark.parametrize("state", [None, State.NO_HAND, State.ARMING, State.LOST])
def test_nothing_is_shown_without_a_hand(state):
    assert pointer_mark(state, None) is None


def test_messages_appear_with_and_without_a_dot():
    alone, beside = pointer_mark(None, "Open your hand to pause"), pointer_mark(State.HOVER, "Open your hand to pause")
    assert alone.shape[1] > 100 and beside.shape[1] > alone.shape[1]
    assert (alone[:, :, :3].max(axis=2) > 200).any()


def test_the_dot_never_takes_a_click_or_the_focus():
    shown = [(State.MOVE, None)]
    focus = user32.GetForegroundWindow()
    overlay = Overlay(lambda: shown[0])
    overlay.start()
    try:
        wait(lambda: user32.IsWindowVisible(overlay._window))
        style = user32.GetWindowLongW(overlay._window, -20)
        assert style & CLICK_THROUGH and style & NEVER_ACTIVE
        assert user32.GetForegroundWindow() == focus
        shown[0] = (None, None)
        wait(lambda: not user32.IsWindowVisible(overlay._window))
    finally:
        overlay.stop()
    assert not any(t.name == "wisp-dot" for t in threading.enumerate())


@pytest.mark.parametrize(("message", "wparam", "away"), [
    (0x02B1, 7, True), (0x02B1, 8, False), (0x02B1, 2, True), (0x02B1, 1, False), (0x0218, 4, True), (0x0218, 0x12, False),
])  # fmt: skip
def test_locking_sleeping_and_switching_users_are_noticed(message, wparam, away):
    told = []
    tray = Tray(lambda: [], None, None, None, None, "Ctrl+Alt+H", on_away=told.append)
    tray._handle(0, message, wparam, 0)
    assert told == [away]


def test_waking_up_while_still_locked_is_not_being_back():
    told = []
    tray = Tray(lambda: [], None, None, None, None, "Ctrl+Alt+H", on_away=told.append)
    for message, wparam in [(0x02B1, 7), (0x0218, 4), (0x0218, 0x12)]:
        tray._handle(0, message, wparam, 0)
    assert told[-1] is True
    tray._handle(0, 0x02B1, 8, 0)
    assert told[-1] is False
