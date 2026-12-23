import sys
import winreg

import pytest

from wisp import startup


@pytest.fixture
def key(monkeypatch):
    """A key of our own, so that a test never changes what starts with Windows."""
    name = r"Software\Wisp-test"
    monkeypatch.setattr(startup, "RUN", name)
    monkeypatch.setattr(startup, "APPROVED", name + r"\Approved")
    yield name
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, name + r"\Approved")
    except FileNotFoundError:
        pass
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, name)


def test_starting_with_windows_can_be_turned_on_and_off(key, monkeypatch):
    monkeypatch.setattr(sys, "executable", r"C:\A folder\Wisp.exe")
    startup.turn(False)  # was never on
    assert not startup.is_on()
    startup.turn(True)
    assert startup.is_on()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as opened:
        assert winreg.QueryValueEx(opened, "Wisp")[0] == '"C:\\A folder\\Wisp.exe" --hidden'
    startup.turn(False)
    assert not startup.is_on()


def test_turning_it_off_in_task_manager_counts(key):
    startup.turn(True)
    for first, on in ((3, False), (2, True)):
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, startup.APPROVED) as made:
            winreg.SetValueEx(made, "Wisp", 0, winreg.REG_BINARY, bytes([first] + [0] * 11))
        assert startup.is_on() is on
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, startup.APPROVED) as made:
        winreg.SetValueEx(made, "Wisp", 0, winreg.REG_BINARY, bytes([3] + [0] * 11))
    startup.turn(True)
    assert startup.is_on()


def test_only_the_installed_app_offers_it():
    assert not startup.is_possible()
