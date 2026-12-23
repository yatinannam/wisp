"""The only module that moves the Windows mouse."""

import atexit
import ctypes
import threading
import time
import winreg
from collections import namedtuple
from ctypes import wintypes

from wisp.cursor import Screen

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
CTRL, WINDOWS, LEFT_ARROW, RIGHT_ARROW = 0x11, 0x5B, 0x25, 0x27
EXTENDED_KEY, KEY_UP = 0x0001, 0x0002
MOVE, ABSOLUTE, VIRTUAL_DESK = 0x0001, 0x8000, 0x4000
WHEEL, SIDEWAYS_WHEEL = 0x0800, 0x1000
LEFT_EDGE, TOP_EDGE, WIDTH, HEIGHT = 76, 77, 78, 79  # of all screens together
SWAPPED_BUTTONS = 23
DOUBLE_CLICK_HEIGHT = 37
PER_MONITOR_AWARE_V2 = -4

DOUBLE_CLICK_OVER_S = 1.5  # longer than any double-click limit Wisp sets

ButtonFlags = namedtuple("ButtonFlags", "left_down left_up right_down right_up")


class _MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("data", wintypes.LONG),  # signed, because the wheel turns both ways
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class _KeyInput(ctypes.Structure):
    _fields_ = [
        ("key", wintypes.WORD),
        ("scan", wintypes.WORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("extra", ctypes.c_size_t),
    ]


class _Union(ctypes.Union):
    _fields_ = [("mouse", _MouseInput), ("keyboard", _KeyInput)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _Union)]


_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_Input), ctypes.c_int]
_user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
_MONITOR_CALLBACK = ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
)
_user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.c_void_p, _MONITOR_CALLBACK, wintypes.LPARAM]


def use_real_pixels():
    """Call before opening any window. Otherwise display scaling makes positions wrong."""
    return bool(_user32.SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2))


def screens():
    found = []

    def add(_monitor, _dc, rect, _data):
        r = rect.contents
        found.append(Screen(r.left, r.top, r.right - r.left, r.bottom - r.top))
        return True

    _user32.EnumDisplayMonitors(None, None, _MONITOR_CALLBACK(add), 0)
    return found


def configured_double_click_ms():
    """The limit the person chose in Windows, whatever it is set to right now."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\Mouse") as key:
            return int(winreg.QueryValueEx(key, "DoubleClickSpeed")[0])
    except (OSError, ValueError):
        return 500


def _set_double_click_ms(ms):
    _user32.SetDoubleClickTime(int(ms))


class DoubleClickTime:
    """Gives double taps more time while Wisp has control, then restores the person's own limit.

    Windows applies this to every program, but forgets it at sign-out, so even a
    crash cannot change it for good.
    """

    def __init__(self, ms):
        self._ms = ms
        self._changed = False

    def __enter__(self):
        if self._ms > configured_double_click_ms():
            self._changed = True
            atexit.register(self.restore)
            _set_double_click_ms(self._ms)
        return self

    def __exit__(self, *_):
        self.restore()

    def restore(self):
        if self._changed:
            self._changed = False
            _set_double_click_ms(configured_double_click_ms())

LEFT_BUTTON, RIGHT_BUTTON = 0x01, 0x02  # to ask whether they are pressed
RETRY_S = 0.1  # between tries to release a button

_user32.GetAsyncKeyState.restype = ctypes.c_short
_user32.GetAsyncKeyState.argtypes = [ctypes.c_int]


def buttons_are_swapped():
    return bool(_user32.GetSystemMetrics(SWAPPED_BUTTONS))


def main_button_is_pressed():
    """What Windows thinks, whether Wisp or a real mouse pressed it."""
    return bool(_user32.GetAsyncKeyState(RIGHT_BUTTON if buttons_are_swapped() else LEFT_BUTTON) & 0x8000)


def button_flags(swapped):
    """Windows swaps injected buttons too, so swap them back to get the main button."""
    first, second = (0x0002, 0x0004), (0x0008, 0x0010)
    return ButtonFlags(*second, *first) if swapped else ButtonFlags(*first, *second)


def to_absolute(pixel, start, size):
    """SendInput's 0 to 65535 units for a pixel, rounded up so Windows lands on that exact pixel."""
    return -(-(pixel - start) * 65536 // size)


class Mouse:
    def __init__(self):
        self.left_is_down = False
        self._lock = threading.RLock()  # the hotkey can release while tracking presses
        self._retrying = False
        self._clicked_at, self._clicked = -10.0, (0, 0)  # time and place of the last click

    def position(self):
        point = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(point))
        return point.x, point.y

    def move_to(self, x, y):
        """Absolute moves skip Windows' own pointer speed and acceleration."""
        edge = _user32.GetSystemMetrics
        self._send(
            MOVE | ABSOLUTE | VIRTUAL_DESK,
            to_absolute(x, edge(LEFT_EDGE), edge(WIDTH)),
            to_absolute(y, edge(TOP_EDGE), edge(HEIGHT)),
        )

    def left_down(self):
        with self._lock:
            self.left_is_down = True
            self._send(button_flags(buttons_are_swapped()).left_down)

    def left_up(self):
        with self._lock:
            self._send(button_flags(buttons_are_swapped()).left_up)
            self.left_is_down = False
            if main_button_is_pressed() and not self._retrying:
                self._retrying = True
                threading.Thread(target=self._insist, name="wisp-release", daemon=True).start()

    def _insist(self):
        """Windows ignores Wisp during a UAC prompt, on the lock screen and in administrator windows."""
        while True:
            time.sleep(RETRY_S)
            with self._lock:
                if self.left_is_down or not main_button_is_pressed():
                    self._retrying = False
                    return
                self._send(button_flags(buttons_are_swapped()).left_up)

    def click(self):
        with self._lock:
            self.left_down()
            self.left_up()
        self._clicked_at, self._clicked = time.monotonic(), self.position()

    def start_drag(self):
        """Press the button to drag or select.

        Right after a click in the same place, Windows would take this for a double-click
        and select whole words. It only does so within a few pixels, so press just above.
        """
        x, y = self.position()
        away = _user32.GetSystemMetrics(DOUBLE_CLICK_HEIGHT) // 2 + 1
        is_near = max(abs(x - self._clicked[0]), abs(y - self._clicked[1])) < away
        if is_near and time.monotonic() - self._clicked_at < DOUBLE_CLICK_OVER_S:
            self.move_to(x, self._clicked[1] - away)
            if self.position()[1] >= y:  # already at the top of the screen
                self.move_to(x, self._clicked[1] + away)
        self.left_down()

    def right_click(self):
        flags = button_flags(buttons_are_swapped())
        self._send(flags.right_down)
        self._send(flags.right_up)

    def scroll(self, across, up):
        """Turn the wheel. 120 units are one notch. Right and up are positive."""
        if up:
            self._send(WHEEL, data=up)
        if across:
            self._send(SIDEWAYS_WHEEL, data=across)

    def switch_desktop(self, forward):
        """Ctrl, Windows and an arrow key, the shortcut Windows uses for this."""
        keys = [CTRL, WINDOWS, RIGHT_ARROW if forward else LEFT_ARROW]
        self._send_keys([(key, True) for key in keys] + [(key, False) for key in reversed(keys)])

    def release_all(self):
        """Let go of anything Wisp is holding. Safe to call at any time."""
        with self._lock:
            if self.left_is_down:
                self.left_up()

    def _send_keys(self, events):
        """Sent in one go, so nothing else can get in between and no key is left down."""
        inputs = (_Input * len(events))()
        for item, (key, is_down) in zip(inputs, events):
            extended = 0 if key == CTRL else EXTENDED_KEY
            item.type = INPUT_KEYBOARD
            item.union.keyboard = _KeyInput(key, 0, extended | (0 if is_down else KEY_UP), 0, 0)
        _user32.SendInput(len(inputs), inputs, ctypes.sizeof(_Input))

    def _send(self, flags, dx=0, dy=0, data=0):
        event = _Input(INPUT_MOUSE, _Union(_MouseInput(dx, dy, data, flags, 0, 0)))
        return _user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(_Input)) == 1
