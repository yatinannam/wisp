"""The dot by the pointer that shows what the hand is doing. Clicks go straight through it."""

import ctypes
import threading
from ctypes import wintypes

from wisp.pictures import pointer_mark
from wisp.winapi import CLOSE, DESTROY, POPUP, WINDOW_PROCEDURE, gdi32, make_bitmap, make_window, user32

WINDOW_CLASS = "WispDot"
TOPMOST, CLICK_THROUGH, LAYERED, NOT_IN_TASKBAR, NEVER_ACTIVE = 0x8, 0x20, 0x80000, 0x80, 0x8000000
STYLE = TOPMOST | CLICK_THROUGH | LAYERED | NOT_IN_TASKBAR | NEVER_ACTIVE
ON_TOP = wintypes.HWND(-1)
KEEP_SIZE, DO_NOT_ACTIVATE, SHOW_WINDOW, HIDE_WINDOW = 0x1, 0x10, 0x40, 0x80
TIMER = 0x0113
BUSY_MS, RESTING_MS = 15, 100
OFFSET = 16  # pixels from the pointer at 100% display scaling, so the arrow does not cover the dot
NEAREST, EFFECTIVE_DPI = 2, 0


class _Blend(ctypes.Structure):
    _fields_ = [("op", ctypes.c_byte), ("flags", ctypes.c_byte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_byte)]


_shcore = ctypes.WinDLL("shcore")
_shcore.GetDpiForMonitor.argtypes = [wintypes.HMONITOR, ctypes.c_int] + [ctypes.POINTER(wintypes.UINT)] * 2
user32.MonitorFromPoint.restype = wintypes.HMONITOR
user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND, wintypes.HDC, ctypes.c_void_p, ctypes.c_void_p, wintypes.HDC, ctypes.c_void_p,
    wintypes.DWORD, ctypes.POINTER(_Blend), wintypes.DWORD,
]  # fmt: skip
gdi32.CreateCompatibleDC.restype, gdi32.CreateCompatibleDC.argtypes = wintypes.HDC, [wintypes.HDC]
gdi32.SelectObject.restype, gdi32.SelectObject.argtypes = wintypes.HANDLE, [wintypes.HDC, wintypes.HANDLE]
gdi32.DeleteDC.argtypes = [wintypes.HDC]


class Overlay:
    """`look` returns (state, notice) and is asked about 60 times a second, so it must be quick."""

    def __init__(self, look):
        self._look = look
        self._procedure = WINDOW_PROCEDURE(self._handle)
        self._window = None
        self._shown = None  # what the window currently looks like
        self._place = None
        self._pace = None
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="wisp-dot", daemon=True)

    def start(self):
        self._thread.start()
        self._ready.wait(3)

    def stop(self):
        if self._window:
            user32.PostMessageW(self._window, CLOSE, 0, 0)
        self._thread.join(timeout=3)

    def _run(self):
        self._window = make_window(WINDOW_CLASS, "Wisp dot", self._procedure, POPUP, STYLE)
        self._set_pace(RESTING_MS)
        self._ready.set()
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.DispatchMessageW(ctypes.byref(message))

    def _handle(self, window, message, wparam, lparam):
        if message == TIMER:
            self._refresh(window)
            return 0
        if message == CLOSE:
            user32.DestroyWindow(window)
            return 0
        if message == DESTROY:
            self._window = None
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(window, message, wparam, lparam)

    def _refresh(self, window):
        state, notice = self._look()
        point = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        scale = _scale_at(point)
        look = (state, notice, scale)
        if look != self._shown:
            self._draw(window, pointer_mark(state, notice, scale))
            self._shown, self._place = look, None
        if self._pace == BUSY_MS:
            place = point.x + round(OFFSET * scale), point.y + round(OFFSET * scale)
            if place != self._place:
                user32.SetWindowPos(window, ON_TOP, *place, 0, 0, KEEP_SIZE | DO_NOT_ACTIVATE | SHOW_WINDOW)
                self._place = place

    def _draw(self, window, picture):
        if picture is None:
            user32.SetWindowPos(window, None, 0, 0, 0, 0, KEEP_SIZE | DO_NOT_ACTIVATE | HIDE_WINDOW | 0x2)
            self._set_pace(RESTING_MS)
            return
        height, width = picture.shape[:2]
        memory, bitmap = gdi32.CreateCompatibleDC(None), make_bitmap(picture, premultiplied=True)
        before = gdi32.SelectObject(memory, bitmap)
        size, corner, blend = wintypes.SIZE(width, height), wintypes.POINT(0, 0), _Blend(0, 0, 255, 1)
        user32.UpdateLayeredWindow(
            window, None, None, ctypes.byref(size), memory, ctypes.byref(corner), 0, ctypes.byref(blend), 2
        )
        gdi32.SelectObject(memory, before)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory)
        self._set_pace(BUSY_MS)

    def _set_pace(self, milliseconds):
        if milliseconds != self._pace:
            self._pace = milliseconds
            user32.SetTimer(self._window, 1, milliseconds, None)


def _scale_at(point):
    across, down = wintypes.UINT(96), wintypes.UINT(96)
    _shcore.GetDpiForMonitor(
        user32.MonitorFromPoint(point, NEAREST), EFFECTIVE_DPI, ctypes.byref(across), ctypes.byref(down)
    )
    return across.value / 96
