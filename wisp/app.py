"""The app: puts the engine, the tray icon, the dot and the window together.

The window has the main thread. The tray and the dot have their own, and hand
anything that touches the window over through a queue.
"""

import atexit
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

from wisp import __version__, log
from wisp.camera import list_cameras
from wisp.config import load, save, settings_path
from wisp.engine import Engine
from wisp.foreground import is_blocked
from wisp.gestures import State
from wisp.hand_model import load_model
from wisp.input_win import use_real_pixels
from wisp.overlay import Overlay
from wisp.pictures import icon
from wisp.settings_window import SettingsWindow
from wisp.tray import SingleInstance, Tray
from wisp.updates import Updater, default_folder

FAST_MS, SLOW_MS = 33, 200
QUIET_BEFORE_UPDATE_S = 600  # with no hand in view and the window closed
SAVE_AFTER_S, SAVE_AGAIN_S = 0.5, 1.0
TOAST_S = 1.6
BLOCKED = "Windows blocks Wisp here (administrator window)"
NO_WINDOW = 0x08000000


def hand_model_path():
    return settings_path().parent / "hand_model.npz"


def own_command(*arguments):
    """How to start Wisp again, from source or from the packaged program."""
    if getattr(sys, "frozen", False):
        # Wisp.exe has no console, so it could not print its result.
        return [str(Path(sys.executable).with_name("wisp-console.exe")), *arguments]
    return [sys.executable, "-m", "wisp", *arguments]


class App:
    def __init__(self, engine=None, window=SettingsWindow, updater=None):
        self.settings, problems = load(settings_path())
        model, model_problem = load_model(hand_model_path())
        self.message = next(iter([*problems, *filter(None, [model_problem])]), None)  # shown in the window
        self.engine = engine or Engine(self.settings, model)
        atexit.register(self.engine.mouse.release_all)
        self._todo = queue.SimpleQueue()  # functions for the window's thread
        self._save_at = None
        self._toast = (None, 0.0)
        self._blocked = False
        self._warning = None
        self._told = None  # the problem the person already knows about
        self._said_goodbye = False
        self._teaching = self._was_on = False
        self._closing = False
        self._icon = None
        self._next_slow = 0.0
        self.tray = Tray(
            self._menu, on_click=lambda: self._later(self.window.show), on_hotkey=self.toggle,
            on_show=lambda: self._later(self.window.show), on_quit=self._quit_for_installer, hotkey=self.settings.hotkey,
            on_away=self._away,
        )  # fmt: skip
        self.overlay = Overlay(self._look)
        self.window = window(self)
        self.engine.on_change = self._changed
        if updater is None and getattr(sys, "frozen", False):  # only the installed app can update itself
            updater = Updater(__version__, default_folder(), api=os.environ.get("WISP_UPDATES"), wanted=lambda: self.settings.updates)
        self.updater = updater
        if updater is not None:
            updater.on_change = self._update_changed
        self._quiet_since = time.monotonic()
        self._installing = False

    # What the window uses

    @property
    def hotkey_problem(self):
        return self.tray.hotkey_problem

    @staticmethod
    def cameras():
        return [camera.name for camera in list_cameras()]

    def apply(self, settings):
        """Use these settings now, and save them once the person stops changing things."""
        if settings.hotkey != self.settings.hotkey:
            self.tray.use_hotkey(settings.hotkey)
        self.settings = settings
        self.engine.apply(settings)
        self._save_at = time.monotonic() + SAVE_AFTER_S

    @property
    def teaching(self):
        return self._teaching

    def toggle(self):
        if not self._teaching:  # the lesson needs the camera for itself
            self.engine.toggle()

    def teach(self, lesson):
        """Run a lesson as a separate program, because it needs the camera for itself."""
        if self._teaching:
            return
        self._teaching = True
        threading.Thread(target=self._teach, args=(lesson,), name="wisp-teach", daemon=True).start()

    def window_closed(self):
        if not self._said_goodbye:
            self._said_goodbye = True
            self.tray.notify("Wisp is still running", "Click this icon to open it again, or right-click it to quit.")

    # Running

    def run(self, show_window, updated=False, stay_off=False):
        self.tray.start()
        if updated:
            self.tray.notify("Wisp is up to date", f"Wisp was updated to {__version__}." + (" It is still off." if stay_off else ""))
        if self.updater is not None:
            self.updater.clean()
            self.updater.start()
        self.overlay.start()
        self.window.refresh()
        if not show_window:
            self.window.hide()
        self._begin(stay_off)
        self.window.after(FAST_MS, self._tick)
        try:
            self.window.mainloop()
        finally:
            self.close()

    def _begin(self, stay_off=False):
        self._changed()
        if self.settings.start_on and not stay_off:
            self.engine.turn_on()

    def close(self):
        if self._closing:
            return
        self._closing = True
        if self.updater is not None:
            self.updater.stop()
            if not self._installing:
                self._installing = self.updater.install(restart=False)  # quitting is a good moment
        self.engine.quit()
        self._save_now()
        self.overlay.stop()
        self.tray.stop()

    def quit(self):
        self._later(self.window.quit)

    def _quit_for_installer(self):
        """The installer or uninstaller asked for this. A second installer would fight with it."""
        self._installing = True
        self.quit()

    def _tick(self):
        # Whatever goes wrong here, there must be a next time: quitting depends on it.
        try:
            while not self._todo.empty():
                self._try(self._todo.get())
            now = time.monotonic()
            self._try(self.window.update_camera)
            if now >= self._next_slow:
                self._next_slow = now + SLOW_MS / 1000
                self._try(lambda: self._look_around(now))
                self._try(self.window.tick)
        finally:
            self.window.after(FAST_MS, self._tick)

    @staticmethod
    def _try(command):
        try:
            command()
        except Exception:
            log.error("In the window")

    def _away(self, away):
        """The computer was locked, goes to sleep or changes hands: let go of the camera until it is back."""
        if away and self.engine.status != "off" and not self._was_on:
            self._was_on = True
            self.engine.turn_off()
        elif not away and self._was_on:
            self._was_on = False
            self.engine.turn_on()

    def _look_around(self, now):
        if self._save_at is not None and now >= self._save_at:
            self._save_now()
        pipeline = self.engine.pipeline
        snap = pipeline.snapshot() if pipeline else None
        self._warning = snap.warning if snap else None
        self._blocked = self.engine.status == "on" and self.engine.state is not State.NO_HAND and is_blocked()
        self._draw_icon()
        self._maybe_update(now)

    def _maybe_update(self, now):
        """Install a waiting update once nobody has used Wisp for a while."""
        busy = self.engine.state not in (None, State.NO_HAND) or self.window.winfo_viewable() or self._teaching
        if busy:
            self._quiet_since = now
        ready = self.updater is not None and self.updater.status == "ready"
        if ready and now - self._quiet_since >= QUIET_BEFORE_UPDATE_S:
            self._install_update()

    def _install_update(self, asked=False):
        # Whoever turned Wisp off must not find the camera on after an update.
        if not self._installing and self.updater.install(restart=True, stay_off=self.engine.status == "off", asked=asked):
            self._installing = True
            self.quit()

    def _update_changed(self):
        """Runs on the updater's thread."""
        if self.updater.status == "ready":
            version = self.updater.version
            self.message = f"Wisp {version} is ready. It installs when you are not using Wisp."
            self.tray.notify(f"Wisp {version} is ready", "It installs by itself when you are not using Wisp, or choose Update in this icon's menu.")

    def _save_now(self):
        if self._save_at is not None:
            try:
                save(self.settings, settings_path())
                self._save_at = None
            except OSError:  # another program has the file open
                log.error("Saving the settings")
                self._save_at = time.monotonic() + SAVE_AGAIN_S

    def _later(self, command):
        self._todo.put(command)

    # Showing what is going on

    def _changed(self):
        """The engine started, stopped or failed. Runs on any thread."""
        status = self.engine.status
        problem = self.engine.problem
        if problem and problem != self._told:
            self.tray.notify("Wisp could not start", problem)
        self._told = problem
        self._toast = ({"on": "Wisp is on", "off": "Wisp is off"}.get(status), time.monotonic() + TOAST_S)
        self._draw_icon()

    def _draw_icon(self):
        status = "paused" if self.engine.state is State.PAUSED else self.engine.status
        look = status, self._warning
        if look != self._icon:
            self._icon = look
            tip = {"on": "Wisp is on", "starting": "Wisp is starting", "paused": "Wisp is paused"}.get(status, "Wisp is off")
            self.tray.show(icon(32, status), f"{tip}\n{self._warning}" if self._warning else tip)

    def _look(self):
        """What to show by the pointer. Asked about 60 times a second, from the dot's thread."""
        text = self.engine.hint or (BLOCKED if self._blocked else None)
        if text is None and time.monotonic() < self._toast[1]:
            text = self._toast[0]
        return (self.engine.state if self.settings.show_dot else None), text

    def _menu(self):
        engine, do = self.engine, self._later
        paused = engine.state is State.PAUSED
        entries = [("Turn off" if engine.status != "off" else "Turn on", False, self.toggle)] if not self._teaching else []
        if engine.status == "on":
            entries.append(("Go on" if paused else "Pause", False, engine.controller.toggle_pause))
        return entries + [
            None,
            ("Camera picture", self.window.camera_is_shown, lambda: do(self.window.toggle_camera)),
            ("Settings", False, lambda: do(lambda: self.window.show("Settings"))),
            ("Gestures", False, lambda: do(lambda: self.window.show("Gestures"))),
            None,
            ("Quit Wisp", False, self.quit),
        ] + ([None, (f"Update to {self.updater.version}", False, lambda: do(lambda: self._install_update(asked=True)))] if self.updater is not None and self.updater.status == "ready" else [])

    # Teaching

    def _teach(self, lesson):
        was_on = self.engine.status != "off"
        self.engine.turn_off()
        self._save_now()
        while self.engine.pipeline is not None:
            time.sleep(0.05)  # the camera has to be free
        try:
            done = subprocess.run(own_command(lesson), capture_output=True, text=True, creationflags=NO_WINDOW)
            lines = (done.stdout if done.returncode == 0 else done.stderr).strip().splitlines()
            self.message = "\n".join(lines) or "The lesson did not finish."
            self.settings, _ = load(settings_path())  # a lesson about waves changes them
            self.engine.apply(self.settings)
            self.engine.model = load_model(hand_model_path())[0] or self.engine.model
        finally:
            self._teaching = False
            self._later(self.window.refresh)
            if was_on:
                self.engine.turn_on()


def run(show_window=True, updated=False, stay_off=False):
    """Start the app, or bring the one that is already running to the front."""
    only = SingleInstance()
    try:
        if not only.is_first:
            only.show_the_other()
            return 0
        use_real_pixels()
        log.start(settings_path().parent)
        log.note(f"Wisp {__version__} started")
        App().run(show_window, updated, stay_off)
        return 0
    finally:
        only.close()
