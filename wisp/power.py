"""Keeps Windows from slowing Wisp down, or waking it late, while it tracks.

Windows moves background programs to slow, power-saving cores. Wisp is always
in the background, because the person is using another window. On the target
laptop this one setting cut tracking delay from about 55 ms to 9 ms.

Windows also rounds short waits up to about 16 ms. Asking for finer timers makes
camera frames and pointer steps more even.
"""

import ctypes
from ctypes import wintypes

PROCESS_POWER_THROTTLING = 4
EXECUTION_SPEED, IGNORE_FINE_TIMERS = 0x1, 0x4
CONTROLLED = EXECUTION_SPEED | IGNORE_FINE_TIMERS


class _State(ctypes.Structure):
    _fields_ = [("version", wintypes.ULONG), ("control", wintypes.ULONG), ("state", wintypes.ULONG)]


_winmm = ctypes.WinDLL("winmm")
_fine_timers = False
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.GetCurrentProcess.restype = wintypes.HANDLE
for _call in (_kernel32.SetProcessInformation, _kernel32.GetProcessInformation):
    _call.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _call.restype = wintypes.BOOL


def allow_background_slowdown(allowed):
    """True if Windows accepted the setting. Older versions may refuse it, which is harmless."""
    # Control 0 lets Windows decide. A control bit with state 0 means "never do this".
    accepted = _send(_kernel32.SetProcessInformation, _State(1, 0 if allowed else CONTROLLED, 0))
    _use_fine_timers(not allowed)
    return accepted


def _use_fine_timers(wanted):
    global _fine_timers
    if wanted != _fine_timers:
        (_winmm.timeBeginPeriod if wanted else _winmm.timeEndPeriod)(1)
        _fine_timers = wanted


def slowdown_is_blocked():
    state = _State(1, 0, 0)
    return _send(_kernel32.GetProcessInformation, state) and (
        state.control & EXECUTION_SPEED != 0 and state.state & EXECUTION_SPEED == 0
    )


def _send(call, state):
    process = _kernel32.GetCurrentProcess()
    return bool(call(process, PROCESS_POWER_THROTTLING, ctypes.byref(state), ctypes.sizeof(state)))
