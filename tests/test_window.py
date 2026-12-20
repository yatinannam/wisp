"""Uses a real window, but sends it messages directly, so the mouse is not touched."""

import ctypes
import time
from ctypes import wintypes

import cv2
import numpy as np
import pytest

from wisp.window import LEFT_UP, MOUSE_MOVE, NC_LEFT_DOWN, ON_TITLE_BAR, SmoothDrag

TITLE = "Wisp window test"
user32 = ctypes.WinDLL("user32")
user32.FindWindowW.restype = wintypes.HWND
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]


@pytest.fixture
def window(monkeypatch):
    cv2.namedWindow(TITLE)
    cv2.moveWindow(TITLE, 200, 150)  # Windows may put it too low to move down
    cv2.imshow(TITLE, np.zeros((200, 300, 3), np.uint8))
    cv2.waitKey(1)
    pointer = wintypes.POINT(500, 400)
    monkeypatch.setattr("wisp.window._pointer", lambda: pointer)
    monkeypatch.setattr("wisp.window._user32.SetForegroundWindow", lambda w: None)
    monkeypatch.setattr("wisp.window._user32.SetCapture", lambda w: None)
    drag = SmoothDrag(TITLE)
    yield user32.FindWindowW(None, TITLE), pointer, drag
    cv2.destroyWindow(TITLE)


def corner(handle):
    rect = wintypes.RECT()
    user32.GetWindowRect(handle, ctypes.byref(rect))
    return rect.left, rect.top


def test_holding_the_title_bar_does_not_block(window):
    handle, _, _ = window
    started = time.perf_counter()
    user32.SendMessageW(handle, NC_LEFT_DOWN, ON_TITLE_BAR, 0)
    assert time.perf_counter() - started < 0.1


def test_the_window_follows_the_pointer_until_release(window):
    handle, pointer, _ = window
    left, top = corner(handle)
    user32.SendMessageW(handle, NC_LEFT_DOWN, ON_TITLE_BAR, 0)
    pointer.x, pointer.y = 540, 425
    user32.SendMessageW(handle, MOUSE_MOVE, 1, 0)
    assert corner(handle) == (left + 40, top + 25)
    user32.SendMessageW(handle, LEFT_UP, 0, 0)
    pointer.x = 900
    user32.SendMessageW(handle, MOUSE_MOVE, 0, 0)
    assert corner(handle) == (left + 40, top + 25)


def test_a_missing_window_is_harmless():
    SmoothDrag("no such window")
