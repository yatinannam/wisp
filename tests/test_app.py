import json
import subprocess
import time
from types import SimpleNamespace

import pytest

from wisp import app as app_module
from wisp import doctor
from wisp.app import BLOCKED, STOPPED, App, own_command
from wisp.config import Settings, load, save, settings_path
from wisp.gestures import State
from wisp.recorder import LastSeconds, load as load_recording, recording_path
from wisp.tracker import TrackResult


class FakeEngine:
    def __init__(self):
        self.status, self.state, self.hint, self.problem, self.pipeline, self.model = "off", None, None, None, None, None
        self.mouse = SimpleNamespace(release_all=lambda: None)
        self.error = None
        self.controller = SimpleNamespace(toggle_pause=lambda: self.calls.append("pause"), paused=True)
        self.recent = LastSeconds()
        self.applied, self.calls = None, []

    @property
    def look(self):
        return self.state

    def turn_on(self):
        self.calls.append("on")

    def turn_off(self):
        self.calls.append("off")

    def toggle(self):
        self.calls.append("toggle")

    def apply(self, settings):
        self.applied = settings


class FakeWindow:
    camera_is_shown = False

    def __init__(self, app):
        self.calls = []

    def winfo_viewable(self):
        return False

    def refresh(self):
        self.calls.append("refresh")

    def show(self, tab=None):
        self.calls.append(("show", tab))


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    return App(engine=FakeEngine(), window=FakeWindow)


def do_waiting(app):
    while not app._todo.empty():
        app._todo.get()()


def test_settings_are_used_at_once_and_saved_after_a_moment(app):
    app.apply(Settings(speed=2.0))
    assert app.engine.applied.speed == 2.0
    app._look_around(time.monotonic())
    assert not settings_path().exists()
    app._look_around(time.monotonic() + 1)
    assert load(settings_path())[0].speed == 2.0


def test_a_new_hotkey_is_used_at_once(app, monkeypatch):
    used = []
    monkeypatch.setattr(app.tray, "use_hotkey", used.append)
    app.apply(Settings(hotkey="Ctrl+Alt+J"))
    app.apply(Settings(hotkey="Ctrl+Alt+J", speed=2.0))
    assert used == ["Ctrl+Alt+J"]


def test_wisp_only_turns_on_by_itself_if_asked(app, monkeypatch):
    for wanted in (True, False):
        app.engine.calls.clear()
        app.settings = Settings(start_on=wanted)
        app._begin()
        assert app.engine.calls == (["on"] if wanted else [])


class FakeUpdater:
    def __init__(self, status="idle", version=None):
        self.status, self.version, self.installed, self.on_change = status, version, [], None

    def install(self, restart=True, stay_off=False, asked=False):
        self.installed.append("stay off" if stay_off else restart)
        self.asked = asked
        return True

    def clean(self):
        pass

    def start(self):
        pass

    def stop(self):
        pass


def test_a_waiting_update_installs_once_wisp_has_been_quiet_for_a_while(app):
    app.updater = FakeUpdater("ready", "0.9.0")
    app.window.winfo_viewable = lambda: False
    app.quit = lambda: app.calls.append("quit") if hasattr(app, "calls") else None
    now = time.monotonic()
    app._quiet_since = now
    app.engine.status, app.engine.state = "on", State.MOVE
    app._maybe_update(now + 2000)
    assert app.updater.installed == []  # someone is using it
    app.engine.state = State.NO_HAND
    app._maybe_update(now + 2001)
    app._maybe_update(now + 2000 + 599)  # quiet since the hand went, at 2000
    assert app.updater.installed == []
    app._maybe_update(now + 2000 + 601)
    assert app.updater.installed == [True]
    app._maybe_update(now + 2001 + 700)
    assert app.updater.installed == [True]  # only once


def test_an_update_never_turns_the_camera_on(app, monkeypatch):
    """Someone who turned Wisp off may be in a call when the update comes."""
    app.updater = FakeUpdater("ready", "0.9.0")
    app.quit = lambda: None
    app.engine.status, app.engine.state = "off", None
    app._maybe_update(app._quiet_since + 700)
    assert app.updater.installed == ["stay off"]
    app._begin(stay_off=True)
    assert app.settings.start_on and "on" not in app.engine.calls


def test_an_open_window_keeps_an_update_waiting(app):
    app.updater = FakeUpdater("ready", "0.9.0")
    app.window.winfo_viewable = lambda: True
    app._maybe_update(time.monotonic() + 5000)
    assert app.updater.installed == []


def test_a_ready_update_is_announced_and_offered(app, monkeypatch):
    said = []
    monkeypatch.setattr(app.tray, "notify", lambda title, text: said.append(title))
    app.updater = FakeUpdater("ready", "0.9.0")
    app._update_changed()
    assert said == ["Wisp 0.9.0 is ready"] and "0.9.0" in app.message
    assert "Update to 0.9.0" in entries(app)


def test_quitting_installs_a_waiting_update_without_starting_again(app, monkeypatch):
    for name in ("quit", "_save_now"):
        monkeypatch.setattr(app.engine, name, lambda *a: None, raising=False)
    monkeypatch.setattr(app.overlay, "stop", lambda: None)
    monkeypatch.setattr(app.tray, "stop", lambda: None)
    app.updater = FakeUpdater("ready", "0.9.0")
    app.close()
    assert app.updater.installed == [False]


def test_turning_updates_off_is_respected(app):
    from wisp.updates import Updater

    checked = []
    made = Updater("0.1.0", ".", fetch=lambda url: checked.append(url), wanted=lambda: app.settings.updates)
    app.apply(Settings(updates=False))
    assert not made._wanted()
    app.apply(Settings(updates=True))
    assert made._wanted()


def entries(app):
    return {e[0]: e[2] for e in app._menu() if e}


def test_the_menu_fits_the_situation(app):
    assert "Turn on" in entries(app) and "Pause" not in entries(app)
    app.engine.status, app.engine.state = "on", State.HOVER
    assert "Turn off" in entries(app) and "Pause" in entries(app)
    app.engine.state = State.PAUSED
    assert "Go on" in entries(app)


def test_menu_commands_that_touch_the_window_wait_for_its_thread(app):
    entries(app)["Settings"]()
    assert app.window.calls == []
    do_waiting(app)
    assert app.window.calls == [("show", "Settings")]


def test_the_first_entry_is_what_a_click_on_the_icon_does(app):
    assert app._menu()[0][0] == "Open Wisp"
    assert app._menu()[-1][0] == "Quit Wisp"


def test_the_last_seconds_are_kept_only_when_asked(app):
    from tests.hands import ASPECT, hand

    app.settings = Settings(camera="Living room", speed=0.7)
    app.engine.status = "on"
    recent = app.engine.recent
    assert not app.that_was_wrong() and app.recordings() == (0, 0)
    for i in range(900):  # 30 seconds
        recent.add(TrackResult(i, i / 30, i / 30, (hand(),), ASPECT))
        if i % 300 == 150:
            recent.note(i / 30, "click")
    assert app.recordings() == (0, 0)
    entries(app)["That was wrong"]()
    do_waiting(app)
    assert app.recordings()[0] == 1 and "Saved" in app._look()[1]
    file = next(recording_path("x").parent.glob("wrong-*.json"))
    kept = load_recording(file)
    assert 19.9 < kept[-1].captured_at - kept[0].captured_at < 20.1
    data = json.loads(file.read_text("utf-8"))
    assert [d["what"] for d in data["did"]] == ["click"] * 2 and data["settings"]["speed"] == 0.7
    assert "Living room" not in file.read_text("utf-8")  # names of cameras are nobody's business
    app.delete_recordings()
    assert app.recordings() == (0, 0)


def test_no_update_installs_while_the_computer_is_locked(app):
    """Wisp is off then, and the new one would stay off."""
    installed = []
    app.quit = lambda: None
    app.updater = SimpleNamespace(status="ready", version="9.0", install=lambda **how: installed.append(how) or True)
    app.engine.status = "on"
    app._away(True)
    app.engine.status = "off"
    now = time.monotonic()
    app._maybe_update(now)
    app._maybe_update(now + 5000)
    assert installed == []
    app._away(False)
    app.engine.status = "on"
    app._maybe_update(now + 5700)
    assert installed == [{"restart": True, "stay_off": False, "asked": False}]


def test_the_finger_lesson_counts_as_saved_positions(app):
    file = settings_path().with_name("hand_samples.npz")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(b"12345")
    model = settings_path().with_name("hand_model.npz")
    model.write_bytes(b"what Wisp learned")
    assert app.recordings() == (1, 5)
    app.delete_recordings()
    assert app.recordings() == (0, 0) and model.exists()


def test_going_on_from_the_window_never_pauses(app):
    app.go_on()
    assert app.engine.calls == ["pause"]
    app.engine.controller.paused = False
    app.go_on()
    assert app.engine.calls == ["pause"]


def test_problems_show_in_the_icon(app, monkeypatch):
    shown = []
    monkeypatch.setattr(app.tray, "show", lambda picture, tip: shown.append(tip))
    app.engine.status, app.engine.error = "on", "broken"
    app._look_around(time.monotonic())
    assert app.warning == STOPPED and STOPPED in shown[-1]
    app.engine.status, app.engine.error, app.engine.problem = "off", None, "The camera is in use."
    app._look_around(time.monotonic())
    assert shown[-1].startswith("Wisp could not start") and "in use" in shown[-1]


def test_what_the_dot_shows(app):
    app.engine.status, app.engine.state = "on", State.MOVE
    assert app._look() == (State.MOVE, None)
    app._blocked_at = time.monotonic()
    assert app._look()[1] == BLOCKED
    app._blocked_at -= 4  # it covers what is next to the pointer
    assert app._look()[1] is None
    app.engine.hint = "Open your hand to pause"
    assert app._look()[1] == "Open your hand to pause"
    app.settings = Settings(show_dot=False)
    assert app._look()[0] is None


def test_turning_on_and_off_is_mentioned_briefly(app):
    app.engine.status = "on"
    app._changed()
    assert app._look()[1] == "Wisp is on"
    app._toast = (app._toast[0], time.monotonic() - 1)
    assert app._look()[1] is None


def test_problems_and_the_goodbye_are_each_said_once(app, monkeypatch):
    said = []
    monkeypatch.setattr(app.tray, "notify", lambda title, text: said.append(text))
    app.engine.problem = "The camera is in use."
    app._changed()
    app._changed()
    app.window_closed()
    app.window_closed()
    assert len(said) == 2
    app.engine.problem = None
    app._changed()
    app.engine.problem = "The camera is in use."
    app._changed()
    assert len(said) == 3


def test_a_broken_settings_file_is_mentioned(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    settings_path().parent.mkdir(parents=True)
    settings_path().write_text("speed = = 3", "utf-8")
    assert "could not be read" in App(engine=FakeEngine(), window=FakeWindow).message


@pytest.mark.parametrize(("code", "message"), [(0, "Wisp has learned your hand"), (2, "No camera was found.")])
def test_a_lesson_turns_wisp_off_and_on_again_and_passes_on_the_result(app, monkeypatch, code, message):
    def lesson(command, **_):
        assert command[-1] == "--teach-waves"
        assert app.engine.calls == ["off"]
        save(Settings(flick_distance=0.8), settings_path())
        out, err = ("a\n" + message, "") if code == 0 else ("", message)
        return subprocess.CompletedProcess(command, code, out, err)

    monkeypatch.setattr(app_module.subprocess, "run", lesson)
    app.engine.status = "on"
    app._teaching = True
    app._teach("--teach-waves")
    assert app.message == ("a\n" + message if code == 0 else message)  # every result, not only the last
    assert app.settings.flick_distance == 0.8
    assert app.engine.calls == ["off", "on"]
    do_waiting(app)
    assert "refresh" in app.window.calls


def test_nothing_else_takes_the_camera_during_a_lesson(app):
    app.toggle()
    assert app.engine.calls == ["toggle"]
    app._teaching = True
    app.toggle()
    assert app.engine.calls == ["toggle"]
    assert app.teaching
    assert "Turn on" not in [entry[0] for entry in app._menu() if entry]


def test_wisp_knows_how_to_start_itself(monkeypatch):
    assert own_command("--teach")[-3:] == ["-m", "wisp", "--teach"]
    monkeypatch.setattr(app_module.sys, "frozen", True, raising=False)
    monkeypatch.setattr(app_module.sys, "executable", r"C:\Programs\Wisp\Wisp.exe")
    assert own_command("--teach") == [r"C:\Programs\Wisp\wisp-console.exe", "--teach"]


def test_a_second_wisp_shows_the_first_and_leaves(monkeypatch):
    shown = []

    class Second:
        is_first = False

        def show_the_other(self):
            shown.append(True)

        def close(self):
            pass

    monkeypatch.setattr(app_module, "SingleInstance", Second)
    monkeypatch.setattr(app_module, "App", lambda: 1 / 0)
    assert app_module.run() == 0
    assert shown == [True]


# The doctor


def snap(**changes):
    import numpy as np

    from wisp.camera import Frame

    values = dict(frame=Frame(np.full((720, 1280, 3), 120, np.uint8), 0.0, 1), camera_fps=30.0, delay_ms=20.0, cpu_percent=5.0)
    return SimpleNamespace(**{**values, **changes})


def test_a_healthy_computer():
    assert {c.verdict for c in doctor.judge(snap())} == {doctor.GOOD}


@pytest.mark.parametrize(
    ("changes", "word"),
    [({"camera_fps": 12.0}, "light"), ({"delay_ms": 90.0}, "Close"), ({"cpu_percent": 40.0}, "40%"), ({"delay_ms": None}, "no results"), ({"frame": None}, "no picture")],
)
def test_problems_are_named_with_advice(changes, word):
    found = [c for c in doctor.judge(snap(**changes)) if c.verdict != doctor.GOOD]
    assert len(found) == 1 and word in found[0].text


def test_no_camera_is_a_problem(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(doctor, "list_cameras", lambda: [])
    assert doctor.run() == 1
    assert "[PROBLEM] Cameras" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("answer", "verdict", "words"),
    [
        ([], doctor.GOOD, "newest"),
        ([{"tag_name": "v9.0.0", "assets": [{"name": "wisp-setup-9.0.0.exe"}]}], doctor.WARNING, "9.0.0 is available"),
        (OSError("offline"), doctor.WARNING, "could not be reached"),
    ],
)
def test_the_doctor_looks_for_updates(answer, verdict, words):
    import json

    def fetch(url):
        if isinstance(answer, Exception):
            raise answer
        return json.dumps(answer).encode()

    check = doctor._updates(Settings(), fetch)
    assert check.verdict == verdict and words in check.text
    assert doctor._updates(Settings(updates=False), fetch).text == "turned off in Settings"


def test_uninstalling_does_not_install_the_waiting_update(app, monkeypatch):
    """The installer and the uninstaller ask Wisp to quit. Two installers at once would fight."""
    app.updater = FakeUpdater("ready", "0.9.0")
    for part in (app.tray, app.overlay):
        monkeypatch.setattr(part, "stop", lambda: None)
    app.engine.quit = lambda: None
    app.window.quit = lambda: None
    app.tray._on_quit()
    do_waiting(app)
    app.close()
    assert app.updater.installed == []


def test_the_doctor_does_not_name_the_person(monkeypatch, tmp_path):
    """People paste its answer into public issues."""
    monkeypatch.setenv("APPDATA", str(tmp_path))
    shown = next(c.text for c in doctor.checks() if c.name == "Settings")
    assert shown == r"%APPDATA%\Wisp\settings.toml"


def test_an_error_does_not_stop_the_window(app, monkeypatch):
    waits, done = [], []
    app.window.after = lambda ms, command: waits.append(command)
    app.window.update_camera = app.window.tick = lambda: None

    def explode():
        raise RuntimeError("broken")

    app._later(explode)
    app._later(lambda: done.append(True))
    app._tick()
    assert len(waits) == 1 and done == [True]
    app.window.update_camera = explode
    app._tick()
    assert len(waits) == 2


def test_settings_that_could_not_be_saved_are_saved_later(app, monkeypatch):
    refused = [True]

    def fragile(settings, path):
        if refused[0]:
            raise PermissionError("a virus scanner has it open")
        save(settings, path)

    monkeypatch.setattr(app_module, "save", fragile)
    app.apply(Settings(speed=2.0))
    now = time.monotonic() + 1
    app._look_around(now)
    refused[0] = False
    app._look_around(now + 3)
    assert load(settings_path())[0].speed == 2.0


def test_wisp_lets_go_of_the_camera_while_the_computer_is_locked(app):
    app.engine.status = "on"
    app._away(True)
    app._away(True)  # locking and then sleeping
    assert app.engine.calls == ["off"]
    app.engine.status = "off"
    app._away(False)
    assert app.engine.calls == ["off", "on"]
    app._away(True)
    app._away(False)
    assert app.engine.calls == ["off", "on"]  # it was off, so it stays off
