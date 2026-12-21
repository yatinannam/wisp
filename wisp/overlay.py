"""The dot by the pointer that shows what the hand is doing. Clicks go straight through it.

The dot sits just below and to the right of the pointer, as close as it can without being covered. Windows draws
pointers in many shapes and sizes, so the overlay looks at the pixels of the pointer that is showing.
"""

import ctypes
import threading
from ctypes import wintypes

import cv2
import numpy as np

from wisp.pictures import REACH, pointer_mark_at, square
from wisp.winapi import CLOSE, DESTROY, POPUP, WINDOW_PROCEDURE, gdi32, make_bitmap, make_window, user32

WINDOW_CLASS = "WispDot"
TOPMOST, CLICK_THROUGH, LAYERED, NOT_IN_TASKBAR, NEVER_ACTIVE = 0x8, 0x20, 0x80000, 0x80, 0x8000000
STYLE = TOPMOST | CLICK_THROUGH | LAYERED | NOT_IN_TASKBAR | NEVER_ACTIVE
ON_TOP = wintypes.HWND(-1)
KEEP_SIZE, DO_NOT_ACTIVATE, SHOW_WINDOW, HIDE_WINDOW = 0x1, 0x10, 0x40, 0x80
TIMER, SETTING_CHANGED, DISPLAY_CHANGED = 0x0113, 0x001A, 0x007E
BUSY_MS, RESTING_MS = 15, 100
GAP = 3  # pixels at 100% display scaling between the pointer and the furthest reach of any dot
WORDS_GAP = 3  # and between the pointer and a message
SIDES = ((1, 1), (-1, 1), (1, -1), (-1, -1))  # below right of the pointer, unless the picture would leave the screen
STAY = 24  # pixels at 100%: the room it takes to go back to a better side, so the dot does not flip to and fro
NEAREST, EFFECTIVE_DPI = 2, 0
ARROW, CURSOR_SIZE, SHOWING, DRAW_NORMAL = 32512, 13, 0x1, 0x3


class _Blend(ctypes.Structure):
    _fields_ = [("op", ctypes.c_byte), ("flags", ctypes.c_byte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_byte)]


class _PointerInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("flags", wintypes.DWORD), ("pointer", wintypes.HANDLE), ("at", wintypes.POINT),
    ]  # fmt: skip


class _IconInfo(ctypes.Structure):
    _fields_ = [
        ("is_icon", wintypes.BOOL), ("x", wintypes.DWORD), ("y", wintypes.DWORD),
        ("mask", wintypes.HBITMAP), ("colour", wintypes.HBITMAP),
    ]  # fmt: skip


class _BitmapSize(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.LONG), ("width", wintypes.LONG), ("height", wintypes.LONG), ("row", wintypes.LONG),
        ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("pixels", ctypes.c_void_p),
    ]  # fmt: skip


class _MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("monitor", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD),
    ]  # fmt: skip


_shcore = ctypes.WinDLL("shcore")
_shcore.GetDpiForMonitor.argtypes = [wintypes.HMONITOR, ctypes.c_int] + [ctypes.POINTER(wintypes.UINT)] * 2
user32.MonitorFromPoint.restype = wintypes.HMONITOR
user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(_MonitorInfo)]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND, wintypes.HDC, ctypes.c_void_p, ctypes.c_void_p, wintypes.HDC, ctypes.c_void_p,
    wintypes.DWORD, ctypes.POINTER(_Blend), wintypes.DWORD,
]  # fmt: skip
user32.GetCursorInfo.argtypes = [ctypes.POINTER(_PointerInfo)]
user32.GetIconInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_IconInfo)]
user32.LoadCursorW.restype, user32.LoadCursorW.argtypes = wintypes.HANDLE, [wintypes.HINSTANCE, ctypes.c_void_p]
user32.DrawIconEx.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.HANDLE] + [ctypes.c_int] * 2 + [
    wintypes.UINT, wintypes.HBRUSH, wintypes.UINT,
]  # fmt: skip
user32.GetSystemMetricsForDpi.argtypes = [ctypes.c_int, wintypes.UINT]
gdi32.CreateCompatibleDC.restype, gdi32.CreateCompatibleDC.argtypes = wintypes.HDC, [wintypes.HDC]
gdi32.SelectObject.restype, gdi32.SelectObject.argtypes = wintypes.HANDLE, [wintypes.HDC, wintypes.HANDLE]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.GetObjectW.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p]
gdi32.GetBitmapBits.argtypes = [wintypes.HBITMAP, wintypes.LONG, ctypes.c_void_p]


class Overlay:
    """`look` returns (state, notice) and is asked about 60 times a second, so it must be quick."""

    def __init__(self, look):
        self._look = look
        self._procedure = WINDOW_PROCEDURE(self._handle)
        self._window = None
        self._shown = None  # what the window currently looks like
        self._place = None
        self._pace = None
        self._side = SIDES[0]
        self._for = None  # what the pictures and offsets below are for
        self._pictures = {}  # for each side of the pointer
        self._offsets = {}  # from the hot spot to the corner of the window, for each pointer and side
        self._pointers = {}  # the shapes of the pointers seen since the dot last showed
        self._scales = {}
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
        if message in (SETTING_CHANGED, DISPLAY_CHANGED):  # perhaps other pointers, or another size
            self._forget()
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
        monitor = user32.MonitorFromPoint(point, NEAREST)
        dpi = _dpi_of(monitor)
        look = (state, notice, self._scale(dpi))
        if look != self._for:
            self._for, self._pictures, self._offsets = look, {}, {}
        if self._picture(SIDES[0]) is None:
            if self._shown != (look, None):
                self._draw(window, None)
                self._shown = (look, None)
                self._forget()
            return
        pointer, screen = self._pointer(dpi), _screen(monitor)
        side, place = self._where(pointer, point, screen)
        if self._shown != (look, side):
            self._draw(window, self._picture(side))
            self._shown, self._place = (look, side), None
        if self._pace == BUSY_MS and place != self._place:
            user32.SetWindowPos(window, ON_TOP, *place, 0, 0, KEEP_SIZE | DO_NOT_ACTIVATE | SHOW_WINDOW)
            self._place = place

    def _where(self, pointer, point, screen):
        """Which side of the pointer the picture goes on, and where the window's corner goes."""
        self._side = self._choose(lambda side, room: _outside(self._box(side, pointer, point)[1], screen, room))
        corner, seen = self._box(self._side, pointer, point)
        return self._side, _inside(corner, seen, screen)

    def _choose(self, outside):
        """The first side the picture fits on, or else the side where the least of it is off the screen.

        A better side than the current one needs some room to spare, so the dot does not flip to and fro.
        """
        now, room = SIDES.index(self._side), round(STAY * self._for[2])
        for n, side in enumerate(SIDES):
            if not outside(side, room if n < now else 0):
                return side
        return min(SIDES, key=lambda side: outside(side, 0))

    def _picture(self, side):
        if side not in self._pictures:
            self._pictures[side] = pointer_mark_at(*self._for, side)
        return self._pictures[side]

    def _box(self, side, pointer, point):
        """Where the window's corner goes on this side of the pointer, and the part of the window that can be seen."""
        key, shape, hot = pointer
        _, notice, scale = self._for
        if (key, side) not in self._offsets:
            picture = self._picture(side)
            dot = _dot_middle(picture, scale, side)
            around = footprint(picture, dot, scale, bool(notice))
            corner = clear_of(shape, hot, around, dot, side, round(WORDS_GAP * scale))
            self._offsets[key, side] = corner, _solid(picture)
        (x, y), (left, top, right, bottom) = self._offsets[key, side]
        x, y = point.x + x, point.y + y
        return (x, y), (x + left, y + top, x + right, y + bottom)

    def _pointer(self, dpi):
        """The shape of the pointer that shows now, measured once for each pointer and screen."""
        info = _PointerInfo(ctypes.sizeof(_PointerInfo))
        user32.GetCursorInfo(ctypes.byref(info))
        handle = info.pointer if info.flags & SHOWING and info.pointer else _arrow()
        key = (handle, dpi)
        if key not in self._pointers:
            self._pointers[key] = (key, *pointer_shape(handle, _cursor_ratio(dpi)))
        return self._pointers[key]

    def _scale(self, dpi):
        if dpi not in self._scales:
            self._scales[dpi] = dpi / 96 * _grow(dpi)
        return self._scales[dpi]

    def _forget(self):
        self._pointers, self._scales, self._offsets = {}, {}, {}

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


def clear_of(pointer, hot, around, dot, side, margin=0):
    """How far from the hot spot the picture's corner goes so that nothing of it is under the pointer.

    The dot moves out from the hot spot along a diagonal, given by `side`, until `around` (see `footprint`) misses
    every pixel of `pointer` grown by `margin`. `dot` is where the dot's middle is in the picture. Returns the
    corner, from the hot spot.
    """
    if margin:
        round_brush = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1,) * 2)
        pointer = cv2.dilate(np.pad(pointer, margin).astype(np.uint8), round_brush) > 0
        hot = (hot[0] + margin, hot[1] + margin)
    height, width = pointer.shape
    tall, wide = around.shape
    step = 0
    while True:
        left, top = hot[0] + side[0] * step - dot[0], hot[1] + side[1] * step - dot[1]
        x0, y0, x1, y1 = max(left, 0), max(top, 0), min(left + wide, width), min(top + tall, height)
        if x0 >= x1 or y0 >= y1:
            break
        if not (pointer[y0:y1, x0:x1] & around[y0 - top : y1 - top, x0 - left : x1 - left]).any():
            break
        step += 1
    return left - hot[0], top - hot[1]


def footprint(picture, dot, scale, has_words):
    """The pixels that must stay clear of the pointer: the dot with room around it, and any message.

    The room is the same for every dot, so the dot does not move when the hand does something else.
    The pointer itself grows by WORDS_GAP in `clear_of`, so the room here is less by that much.
    """
    height, width = picture.shape[:2]
    rows, columns = np.ogrid[:height, :width]
    room = (REACH + GAP - WORDS_GAP) * scale
    near_dot = (columns + 0.5 - dot[0]) ** 2 + (rows + 0.5 - dot[1]) ** 2 <= room**2
    return near_dot | (picture[:, :, 3] > 0) if has_words else near_dot


def pointer_shape(handle, ratio=1.0):
    """Which pixels of a pointer can be seen, and its hot spot, as Windows draws it on this screen."""
    info = _IconInfo()
    if not user32.GetIconInfo(handle, ctypes.byref(info)):
        return np.zeros((1, 1), bool), (0, 0)
    size = _BitmapSize()
    gdi32.GetObjectW(info.mask, ctypes.sizeof(size), ctypes.byref(size))
    width, height = size.width, size.height if info.colour else size.height // 2  # a mask alone holds two pictures
    for bitmap in (info.mask, info.colour):
        if bitmap:
            gdi32.DeleteObject(bitmap)
    on_white, on_black = (_drawn(handle, width, height, shade) for shade in (255, 0))
    seen = (on_white[:, :, :3] < 250).any(axis=2) | (on_black[:, :, :3] > 5).any(axis=2)
    hot = (info.x, info.y)
    if ratio != 1:  # Windows draws the same pointer larger on a screen with more pixels per inch
        seen = cv2.resize(seen.astype(np.uint8), None, fx=ratio, fy=ratio, interpolation=cv2.INTER_NEAREST) > 0
        hot = (round(hot[0] * ratio), round(hot[1] * ratio))
    return seen, hot


def _drawn(handle, width, height, shade):
    memory = gdi32.CreateCompatibleDC(None)
    bitmap = make_bitmap(np.full((height, width, 4), shade, np.uint8), premultiplied=False)
    before = gdi32.SelectObject(memory, bitmap)
    user32.DrawIconEx(memory, 0, 0, handle, width, height, 0, None, DRAW_NORMAL)
    pixels = np.zeros((height, width, 4), np.uint8)
    gdi32.GetBitmapBits(bitmap, pixels.size, pixels.ctypes.data)
    gdi32.SelectObject(memory, before)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(memory)
    return pixels


def _dot_middle(picture, scale, side):
    """Where the middle of the dot is in the picture: in the corner nearest the pointer."""
    size, (height, width) = square(scale), picture.shape[:2]
    across = size // 2 if side[0] > 0 else width - size + size // 2
    down = size // 2 if side[1] > 0 else height - size + size // 2
    return across, down


def _outside(seen, screen, room):
    """How many pixels of the box are off the screen, with `room` to spare on every edge."""
    left, top, right, bottom = seen
    edges = (screen[0] + room - left, screen[1] + room - top, right - screen[2] + room, bottom - screen[3] + room)
    return sum(max(0, edge) for edge in edges)


def _inside(corner, seen, screen):
    """The corner moved just enough to keep what can be seen on the screen."""
    across = max(min(0, screen[2] - seen[2]), screen[0] - seen[0])
    down = max(min(0, screen[3] - seen[3]), screen[1] - seen[1])
    return corner[0] + across, corner[1] + down


def _solid(picture):
    """The part of a picture that is not see-through: left, top, right, bottom."""
    rows, columns = np.nonzero(picture[:, :, 3])
    return int(columns.min()), int(rows.min()), int(columns.max()) + 1, int(rows.max()) + 1


def _screen(monitor):
    info = _MonitorInfo(ctypes.sizeof(_MonitorInfo))
    user32.GetMonitorInfoW(monitor, ctypes.byref(info))
    edge = info.monitor
    return edge.left, edge.top, edge.right, edge.bottom


def _arrow():
    return user32.LoadCursorW(None, ctypes.c_void_p(ARROW))


def _cursor_ratio(dpi):
    """How much larger Windows draws pointers on this screen than their pictures are."""
    here, usual = (user32.GetSystemMetricsForDpi(CURSOR_SIZE, d) for d in (dpi, user32.GetDpiForSystem()))
    return here / usual


def _grow(dpi):
    """Larger pointers, chosen in Windows' settings for people who see less well, get a larger dot, but less so."""
    shape, _ = pointer_shape(_arrow(), _cursor_ratio(dpi))
    return max(1.0, shape.shape[1] / (32 * dpi / 96)) ** 0.5


def _dpi_of(monitor):
    across, down = wintypes.UINT(96), wintypes.UINT(96)
    _shcore.GetDpiForMonitor(monitor, EFFECTIVE_DPI, ctypes.byref(across), ctypes.byref(down))
    return across.value
