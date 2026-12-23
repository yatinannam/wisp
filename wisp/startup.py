"""Starts Wisp together with Windows, if the person asks for it. Only the installed app can do this."""

import sys
import winreg

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"  # the uninstaller removes our entry too
NAME = "Wisp"


def is_possible():
    return bool(getattr(sys, "frozen", False))


def is_on():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as key:
            return winreg.QueryValueEx(key, NAME)[0] == _command()
    except OSError:
        return False


def turn(on):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as key:
        if on:
            winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(key, NAME)
            except FileNotFoundError:
                pass


def _command():
    return f'"{sys.executable}" --hidden'
