"""Starts Wisp together with Windows, if the person asks for it. Only the installed app can do this."""

import sys
import winreg

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"  # the uninstaller removes our entry too
APPROVED = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"  # what Task Manager writes
NAME = "Wisp"


def is_possible():
    return bool(getattr(sys, "frozen", False))


def is_on():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            if winreg.QueryValueEx(key, NAME)[0] != _command():
                return False
    except OSError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED) as key:
            return not winreg.QueryValueEx(key, NAME)[0][0] % 2  # an odd first byte means turned off there
    except (OSError, IndexError):
        return True


def turn(on):
    _forget(APPROVED)  # turning it on here must also undo turning it off in Task Manager
    if on:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, _command())
    else:
        _forget(RUN)


def _forget(where):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, where, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, NAME)
    except FileNotFoundError:
        pass


def _command():
    return f'"{sys.executable}" --hidden'
