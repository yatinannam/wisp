"""Keeps MediaPipe from sending usage statistics to Google.

MediaPipe reports its version, the kind of system, times and speed about once a minute
while it runs. It has no setting to turn that off. Its library reaches the internet only
through Windows' WinINet functions, so Wisp replaces those, for this one library and only
inside its own process, with functions that do nothing. The preparations claim to have
worked, because MediaPipe ends the whole program otherwise. Sending always fails.

The file on disk stays as Google made it. tests/test_statistics.py fails if a new
MediaPipe uses other functions or finds another way out.
"""

import ctypes
import threading
from ctypes import wintypes

from mediapipe.tasks.python.core import mediapipe_c_bindings

NETWORK = "wininet.dll"
# Machine code that returns 0 or 1 whatever it is asked, because MediaPipe may still call it
# while Python is shutting down.
SAY_NO = b"\x31\xc0\xc3"  # xor eax, eax; ret
SAY_YES = b"\xb8\x01\x00\x00\x00\xc3"  # mov eax, 1; ret
PRETEND = {
    "InternetOpenA", "InternetConnectA", "HttpOpenRequestA", "HttpAddRequestHeadersA", "InternetSetOptionA",
    "InternetCloseHandle",
}  # fmt: skip
RESERVE_AND_COMMIT, READ_WRITE, EXECUTE_READ = 0x3000, 0x04, 0x20
IMPORTS_AT = 24 + 112 + 8  # from the PE header to the address of the import table, in 64-bit files
ENTRY_SIZE = 20
BY_NUMBER = 1 << 63

_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel32.VirtualAlloc.restype = ctypes.c_void_p
_kernel32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
_kernel32.VirtualProtect.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
_lock = threading.Lock()
_answers = {}  # where the replacements are


def library():
    """MediaPipe's library, loaded the way MediaPipe loads it itself."""
    return mediapipe_c_bindings.load_raw_library()


def block():
    """Cut the library off. Returns the names of the functions that now do nothing."""
    with _lock:
        slots = network_imports(library())
        if not slots:
            raise RuntimeError("Wisp could not switch off MediaPipe's usage statistics, so it does not start tracking.")
        for name, slot in slots.items():
            code = SAY_YES if name in PRETEND else SAY_NO
            if code not in _answers:
                _answers[code] = _make(code)
            before = _protect(slot, 8, READ_WRITE)
            ctypes.c_void_p.from_address(slot).value = _answers[code]
            _protect(slot, 8, before)
        return set(slots)


def network_imports(library):
    """Where the library keeps the address of each WinINet function, by name."""
    base, found = library._handle, {}
    for name, names, slots in _imports(base):
        if name != NETWORK:
            continue
        for i in range(1000):
            entry = ctypes.c_uint64.from_address(base + names + 8 * i).value
            if not entry:
                break
            function = f"number {entry & 0xFFFF}" if entry & BY_NUMBER else ctypes.string_at(base + entry + 2).decode()
            found[function] = base + slots + 8 * i
    return found


def libraries_used(library):
    return {name for name, _, _ in _imports(library._handle)}


def _imports(base):
    """(library name, where its function names are, where their addresses are) for each import."""
    header = base + ctypes.c_uint32.from_address(base + 0x3C).value
    entry = base + ctypes.c_uint32.from_address(header + IMPORTS_AT).value
    while True:
        names, _, _, name, slots = (ctypes.c_uint32 * 5).from_address(entry)
        if not name:
            return
        yield ctypes.string_at(base + name).decode().lower(), names or slots, slots
        entry += ENTRY_SIZE


def _make(code):
    place = _kernel32.VirtualAlloc(None, len(code), RESERVE_AND_COMMIT, READ_WRITE)
    if not place:
        raise ctypes.WinError(ctypes.get_last_error())
    ctypes.memmove(place, code, len(code))
    _protect(place, len(code), EXECUTE_READ)
    return place


def _protect(place, size, how):
    before = wintypes.DWORD()
    if not _kernel32.VirtualProtect(place, size, how, ctypes.byref(before)):
        raise ctypes.WinError(ctypes.get_last_error())
    return before.value
