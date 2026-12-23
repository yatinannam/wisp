"""The tray icon, its menu and the hotkey.

They live on a thread that never waits for tracking, so the hotkey works even if
tracking hangs. Commands are plain functions and run on this thread, so they must be quick.
"""

import ctypes
import threading
from ctypes import wintypes

from wisp.winapi import CLOSE, DESTROY, WINDOW_PROCEDURE, kernel32, make_icon, make_window, user32

WINDOW_CLASS = "WispTray"
FROM_ICON, SHOW_YOURSELF, NEW_HOTKEY = 0x8001, 0x8002, 0x8003
SESSION_CHANGED, POWER_CHANGED = 0x02B1, 0x0218
# Locked, or another person signed in. The computer goes to sleep. And the ways back.
AWAY = {
    (SESSION_CHANGED, 7): ("locked", True), (SESSION_CHANGED, 8): ("locked", False),
    (SESSION_CHANGED, 2): ("switched", True), (SESSION_CHANGED, 1): ("switched", False),
    (POWER_CHANGED, 4): ("asleep", True), (POWER_CHANGED, 0x12): ("asleep", False),
}  # fmt: skip
QUIT_YOURSELF = 0x8004  # sent by the installer, see packaging/installer.nsi
HOTKEY, LEFT_CLICK, DOUBLE_CLICK, RIGHT_CLICK, BALLOON_CLICK = 0x0312, 0x0202, 0x0203, 0x0205, 0x0405
ADD, CHANGE, REMOVE = 0, 1, 2
HAS_MESSAGE, HAS_ICON, HAS_TIP, HAS_BALLOON = 0x01, 0x02, 0x04, 0x10
CHECKED, SEPARATOR, BOLD = 0x0008, 0x0800, 0x1000
RETURN_COMMAND, RIGHT_BUTTON = 0x0100, 0x0002
MODIFIERS = {"alt": 0x1, "ctrl": 0x2, "shift": 0x4, "win": 0x8}
NO_REPEAT = 0x4000
ALREADY_EXISTS = 183


class _IconData(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("window", wintypes.HWND), ("id", wintypes.UINT), ("flags", wintypes.UINT),
        ("message", wintypes.UINT), ("icon", wintypes.HICON), ("tip", wintypes.WCHAR * 128),
        ("state", wintypes.DWORD), ("state_mask", wintypes.DWORD), ("balloon", wintypes.WCHAR * 256),
        ("version", wintypes.UINT), ("balloon_title", wintypes.WCHAR * 64), ("balloon_flags", wintypes.DWORD),
        ("guid", ctypes.c_byte * 16), ("balloon_icon", wintypes.HICON),
    ]  # fmt: skip


_shell32 = ctypes.WinDLL("shell32")
_shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(_IconData)]
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.SetMenuDefaultItem.argtypes = [wintypes.HMENU, wintypes.UINT, wintypes.UINT]
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT] + [ctypes.c_int] * 3 + [wintypes.HWND, ctypes.c_void_p]
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.FindWindowW.restype = wintypes.HWND
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


def parse_hotkey(text):
    """(modifiers, key) for text like "Ctrl+Alt+H" or "F9". Raises ValueError if Windows could not use it."""
    *names, key = [part.strip().lower() for part in text.split("+")]
    is_function_key = key[:1] == "f" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24
    if (not names and not is_function_key) or any(name not in MODIFIERS for name in names):
        raise ValueError(f'"{text}" needs Ctrl, Alt, Shift or Win and one more key, for example Ctrl+Alt+H.')
    if len(key) == 1 and key.isascii() and key.isalnum():
        code = ord(key.upper())
    elif is_function_key:
        code = 0x6F + int(key[1:])
    else:
        raise ValueError(f'"{text}" must end with a letter, a digit or F1 to F24.')
    return sum({MODIFIERS[name] for name in names}), code


class SingleInstance:
    """Only the first Wisp may run. Others ask it to show its window."""

    def __init__(self, name="WispSingleInstance"):
        self._handle = kernel32.CreateMutexW(None, False, name)
        self.is_first = ctypes.get_last_error() != ALREADY_EXISTS

    @staticmethod
    def show_the_other():
        window = user32.FindWindowW(WINDOW_CLASS, None)
        return bool(window) and bool(user32.PostMessageW(window, SHOW_YOURSELF, 0, 0))

    def close(self):
        if self._handle:
            kernel32.CloseHandle(self._handle)
            self._handle = None


class Tray:
    """`menu` returns a list of (label, is_checked, command), or None for a line between entries."""

    def __init__(self, menu, on_click, on_hotkey, on_show, on_quit, hotkey, on_away=lambda away: None):
        self._menu, self._on_click, self._on_hotkey = menu, on_click, on_hotkey
        self._on_show, self._on_quit, self._on_away = on_show, on_quit, on_away
        self._away_for = set()  # reasons
        self._hotkey = hotkey
        self.hotkey_problem = None  # why the hotkey does not work, if it does not
        self._procedure = WINDOW_PROCEDURE(self._handle)  # Windows keeps a pointer to this
        self._explorer_restarted = user32.RegisterWindowMessageW("TaskbarCreated")
        self._window = self._icon = None
        self._tip = "Wisp"
        self._lock = threading.Lock()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="wisp-tray", daemon=True)

    def start(self):
        self._thread.start()
        self._ready.wait(3)

    def stop(self):
        if self._window:
            user32.PostMessageW(self._window, CLOSE, 0, 0)
        self._thread.join(timeout=3)

    def show(self, picture, tip):
        """Change the icon and the text that appears when the pointer rests on it."""
        with self._lock:
            old, self._icon, self._tip = self._icon, make_icon(picture), tip[:127]
            self._send(CHANGE, HAS_ICON | HAS_TIP)
            if old:
                user32.DestroyIcon(old)

    def notify(self, title, text):
        self._send(CHANGE, HAS_BALLOON, balloon_title=title[:63], balloon=text[:255])

    def use_hotkey(self, hotkey):
        self._hotkey = hotkey
        if self._window:
            user32.SendMessageTimeoutW(wintypes.HWND(self._window), NEW_HOTKEY, 0, 0, 0, 1000, None)

    def _send(self, action, flags, **extra):
        if not self._window:
            return
        data = _IconData(window=self._window, id=1, flags=flags, message=FROM_ICON, icon=self._icon, tip=self._tip, **extra)
        data.size = ctypes.sizeof(data)
        _shell32.Shell_NotifyIconW(action, ctypes.byref(data))

    def _run(self):
        self._window = make_window(WINDOW_CLASS, "Wisp", self._procedure)
        self._register_hotkey()
        ctypes.windll.wtsapi32.WTSRegisterSessionNotification(wintypes.HWND(self._window), 0)  # about locking
        self._send(ADD, HAS_MESSAGE | HAS_ICON | HAS_TIP)
        self._ready.set()
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))
        if self._icon:
            user32.DestroyIcon(self._icon)

    def _handle(self, window, message, wparam, lparam):
        if message == FROM_ICON:
            event = lparam & 0xFFFF
            if event == LEFT_CLICK or event == BALLOON_CLICK:
                self._on_click()
            elif event == RIGHT_CLICK:
                self._open_menu(window)
            return 0
        if message == HOTKEY:
            self._on_hotkey()
            return 0
        if message == SHOW_YOURSELF:
            self._on_show()
            return 0
        if (message, wparam) in AWAY:
            reason, away = AWAY[message, wparam]
            (self._away_for.add if away else self._away_for.discard)(reason)
            self._on_away(bool(self._away_for))  # a computer can wake up and still be locked
            return 1
        if message == QUIT_YOURSELF:
            self._on_quit()
            return 0
        if message == NEW_HOTKEY:
            self._register_hotkey()
            return 0
        if message == self._explorer_restarted:
            self._send(ADD, HAS_MESSAGE | HAS_ICON | HAS_TIP)
            return 0
        if message == CLOSE:
            self._send(REMOVE, 0)
            user32.UnregisterHotKey(window, 1)
            user32.DestroyWindow(window)
            return 0
        if message == DESTROY:
            self._window = None
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(window, message, wparam, lparam)

    def _register_hotkey(self):
        user32.UnregisterHotKey(self._window, 1)
        try:
            modifiers, key = parse_hotkey(self._hotkey)
        except ValueError as problem:
            self.hotkey_problem = str(problem)
            return
        worked = user32.RegisterHotKey(self._window, 1, modifiers | NO_REPEAT, key)
        self.hotkey_problem = None if worked else f"Another program already uses {self._hotkey}."

    def _open_menu(self, window):
        entries, menu = self._menu(), user32.CreatePopupMenu()
        for i, entry in enumerate(entries, 1):
            if entry is None:
                user32.AppendMenuW(menu, SEPARATOR, 0, None)
            else:
                user32.AppendMenuW(menu, CHECKED if entry[1] else 0, i, entry[0])
        user32.SetMenuDefaultItem(menu, 1, 0)  # what a click on the icon does, in bold
        point = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(point))
        user32.SetForegroundWindow(window)  # otherwise the menu stays open when clicking elsewhere
        chosen = user32.TrackPopupMenu(menu, RETURN_COMMAND | RIGHT_BUTTON, point.x, point.y, 0, window, None)
        user32.DestroyMenu(menu)
        if chosen:
            entries[chosen - 1][2]()
