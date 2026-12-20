"""The Windows calls that the tray icon and the pointer overlay share."""

import ctypes
from ctypes import wintypes

import numpy as np

LRESULT = ctypes.c_ssize_t
WINDOW_PROCEDURE = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
POPUP = 0x80000000
OWN_PROCEDURE = -4
CLOSE, DESTROY, QUIT = 0x0010, 0x0002, 0x0012

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class WindowClass(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT), ("procedure", WINDOW_PROCEDURE), ("class_extra", ctypes.c_int),
        ("window_extra", ctypes.c_int), ("instance", wintypes.HINSTANCE), ("icon", wintypes.HICON),
        ("cursor", wintypes.HANDLE), ("background", wintypes.HBRUSH), ("menu", wintypes.LPCWSTR),
        ("name", wintypes.LPCWSTR),
    ]  # fmt: skip


class _BitmapHeader(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG), ("planes", wintypes.WORD),
        ("bits", wintypes.WORD), ("compression", wintypes.DWORD), ("image_size", wintypes.DWORD),
        ("x", wintypes.LONG), ("y", wintypes.LONG), ("used", wintypes.DWORD), ("important", wintypes.DWORD),
    ]  # fmt: skip


class _IconInfo(ctypes.Structure):
    _fields_ = [
        ("is_icon", wintypes.BOOL), ("x", wintypes.DWORD), ("y", wintypes.DWORD),
        ("mask", wintypes.HBITMAP), ("colour", wintypes.HBITMAP),
    ]  # fmt: skip


def _declare(function, result, *arguments):
    function.restype, function.argtypes = result, arguments


_HANDLE, _INT, _UINT, _BOOL = wintypes.HANDLE, ctypes.c_int, wintypes.UINT, wintypes.BOOL
_declare(kernel32.GetModuleHandleW, wintypes.HMODULE, wintypes.LPCWSTR)
_declare(user32.RegisterClassW, wintypes.ATOM, ctypes.POINTER(WindowClass))
_declare(user32.SetWindowLongPtrW, ctypes.c_void_p, wintypes.HWND, _INT, ctypes.c_void_p)
_declare(
    user32.CreateWindowExW, wintypes.HWND, wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    _INT, _INT, _INT, _INT, wintypes.HWND, _HANDLE, wintypes.HINSTANCE, ctypes.c_void_p,
)  # fmt: skip
_declare(user32.DefWindowProcW, LRESULT, wintypes.HWND, _UINT, wintypes.WPARAM, wintypes.LPARAM)
_declare(user32.DestroyWindow, _BOOL, wintypes.HWND)
_declare(user32.PostMessageW, _BOOL, wintypes.HWND, _UINT, wintypes.WPARAM, wintypes.LPARAM)
_declare(user32.GetDC, wintypes.HDC, wintypes.HWND)
_declare(user32.ReleaseDC, _INT, wintypes.HWND, wintypes.HDC)
_declare(user32.CreateIconIndirect, wintypes.HICON, ctypes.POINTER(_IconInfo))
_declare(user32.DestroyIcon, _BOOL, wintypes.HICON)
_declare(gdi32.CreateDIBSection, wintypes.HBITMAP, wintypes.HDC, ctypes.POINTER(_BitmapHeader), _UINT,
         ctypes.POINTER(ctypes.c_void_p), _HANDLE, wintypes.DWORD)  # fmt: skip
_declare(gdi32.CreateBitmap, wintypes.HBITMAP, _INT, _INT, _UINT, _UINT, ctypes.c_void_p)
_declare(gdi32.DeleteObject, _BOOL, _HANDLE)
_NEUTRAL = ctypes.cast(user32.DefWindowProcW, WINDOW_PROCEDURE)


def make_window(class_name, title, procedure, style=0, extended=0):
    """A window on the calling thread. Keep `procedure` alive for as long as the window exists."""
    instance = kernel32.GetModuleHandleW(None)
    # Windows of one class share its procedure, so the class gets a neutral one and each window its own.
    user32.RegisterClassW(ctypes.byref(WindowClass(procedure=_NEUTRAL, instance=instance, name=class_name)))
    window = user32.CreateWindowExW(extended, class_name, title, style, 0, 0, 0, 0, None, None, instance, None)
    if not window:
        raise ctypes.WinError(ctypes.get_last_error())
    user32.SetWindowLongPtrW(window, OWN_PROCEDURE, ctypes.cast(procedure, ctypes.c_void_p))
    return window


def make_bitmap(picture, premultiplied):
    """A Windows bitmap from a BGRA picture. Free it with gdi32.DeleteObject."""
    height, width = picture.shape[:2]
    header = _BitmapHeader(ctypes.sizeof(_BitmapHeader), width, -height, 1, 32)
    memory = ctypes.c_void_p()
    bitmap = gdi32.CreateDIBSection(None, ctypes.byref(header), 0, ctypes.byref(memory), None, 0)
    pixels = picture.astype(np.uint16)
    if premultiplied:
        pixels[:, :, :3] = pixels[:, :, :3] * pixels[:, :, 3:] // 255
    inside = (ctypes.c_ubyte * pixels.size).from_address(memory.value)
    np.ctypeslib.as_array(inside)[:] = pixels.astype(np.uint8).ravel()
    return bitmap


def make_icon(picture):
    """A Windows icon from a square BGRA picture. Free it with user32.DestroyIcon."""
    size = picture.shape[0]
    colour = make_bitmap(picture, premultiplied=False)
    mask = gdi32.CreateBitmap(size, size, 1, 1, None)
    icon = user32.CreateIconIndirect(ctypes.byref(_IconInfo(True, 0, 0, mask, colour)))
    gdi32.DeleteObject(colour)
    gdi32.DeleteObject(mask)
    return icon
