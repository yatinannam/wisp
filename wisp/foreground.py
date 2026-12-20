"""Finds out whether Windows would block Wisp from the window the person is using.

Programs with administrator rights ignore simulated input from programs without them.
"""

import ctypes
from ctypes import wintypes

from wisp.winapi import kernel32, user32

QUERY_LIMITED, QUERY_TOKEN, ELEVATION = 0x1000, 0x0008, 20

_advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
_advapi32.GetTokenInformation.argtypes = [
    wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)
]  # fmt: skip
user32.GetForegroundWindow.restype = user32.WindowFromPoint.restype = wintypes.HWND
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]


def is_administrator():
    return bool(ctypes.windll.shell32.IsUserAnAdmin())


def is_blocked():
    """True if the window in front, or the one under the pointer, has rights that Wisp lacks."""
    if is_administrator():
        return False
    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return any(_has_more_rights(w) for w in {user32.GetForegroundWindow(), user32.WindowFromPoint(point)} if w)


def _has_more_rights(window):
    process_id = wintypes.DWORD()
    user32.GetWindowThreadProcessId(window, ctypes.byref(process_id))
    process = kernel32.OpenProcess(QUERY_LIMITED, False, process_id.value)
    if not process:
        return False  # a system process such as the lock screen, about which nothing can be said
    token = wintypes.HANDLE()
    try:
        if not _advapi32.OpenProcessToken(process, QUERY_TOKEN, ctypes.byref(token)):
            return True  # Windows only refuses this for programs with more rights
        elevated, size = wintypes.DWORD(), wintypes.DWORD()
        _advapi32.GetTokenInformation(token, ELEVATION, ctypes.byref(elevated), 4, ctypes.byref(size))
        return bool(elevated.value)
    finally:
        if token:
            kernel32.CloseHandle(token)
        kernel32.CloseHandle(process)
