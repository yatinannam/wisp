"""Lets the camera window be dragged without its picture freezing.

While a title bar is held, Windows runs its own loop and the program gets no turn
to draw. People move Wisp's window with Wisp itself, so it must keep going.
"""

import ctypes
from ctypes import wintypes

NC_LEFT_DOWN, MOUSE_MOVE, LEFT_UP, CAPTURE_LOST = 0x00A1, 0x0200, 0x0202, 0x0215
ON_TITLE_BAR = 2
WINDOW_PROCEDURE = -4
KEEP_SIZE, KEEP_ORDER, DO_NOT_ACTIVATE = 0x0001, 0x0004, 0x0010

_PROCEDURE = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
)
_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.FindWindowW.restype = wintypes.HWND
_user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
_user32.SetWindowLongPtrW.restype = ctypes.c_void_p
_user32.CallWindowProcW.argtypes = [
    ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
]  # fmt: skip
_user32.CallWindowProcW.restype = ctypes.c_ssize_t
_user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
_user32.SetCapture.argtypes = [wintypes.HWND]


class SmoothDrag:
    """Takes over title bar drags. Keep this object for as long as the window exists."""

    def __init__(self, title):
        self._window = _user32.FindWindowW(None, title)
        self._grabbed_at = None  # pointer position inside the window
        self._procedure = _PROCEDURE(self._handle)  # Windows keeps a pointer to this
        self._original = None
        if self._window:
            self._original = _user32.SetWindowLongPtrW(
                self._window, WINDOW_PROCEDURE, ctypes.cast(self._procedure, ctypes.c_void_p)
            )

    def _handle(self, window, message, wparam, lparam):
        if message == NC_LEFT_DOWN and wparam == ON_TITLE_BAR:
            corner, pointer = wintypes.RECT(), _pointer()
            _user32.GetWindowRect(window, ctypes.byref(corner))
            self._grabbed_at = pointer.x - corner.left, pointer.y - corner.top
            _user32.SetForegroundWindow(window)
            _user32.SetCapture(window)
            return 0
        if self._grabbed_at and message == MOUSE_MOVE:
            pointer = _pointer()
            left, top = pointer.x - self._grabbed_at[0], pointer.y - self._grabbed_at[1]
            _user32.SetWindowPos(window, None, left, top, 0, 0, KEEP_SIZE | KEEP_ORDER | DO_NOT_ACTIVATE)
            return 0
        if self._grabbed_at and message in (LEFT_UP, CAPTURE_LOST):
            self._grabbed_at = None
            if message == LEFT_UP:
                _user32.ReleaseCapture()
            return 0
        return _user32.CallWindowProcW(self._original, window, message, wparam, lparam)


def _pointer():
    point = wintypes.POINT()
    _user32.GetCursorPos(ctypes.byref(point))
    return point
