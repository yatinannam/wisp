import runpy
from dataclasses import fields
from pathlib import Path
from types import SimpleNamespace

import customtkinter as ctk
import numpy as np
import pytest

from wisp.camera import Frame
from wisp.config import Settings
from wisp.gestures import State
from wisp.pictures import ICON_FILE
from wisp.settings_window import GESTURES, STATES, SettingsWindow


class FakeApp:
    def __init__(self):
        self.settings = Settings()
        self.message = self.hotkey_problem = None
        self.lessons, self.toggled = [], 0
        self.engine = SimpleNamespace(status="off", state=None, problem=None, pipeline=None, toggle=self._toggle)

    def _toggle(self):
        self.toggled += 1

    def cameras(self):
        return ["1080p FHD Camera"]

    def apply(self, settings):
        self.settings = settings

    def teach(self, lesson):
        self.lessons.append(lesson)


@pytest.fixture(scope="module")
def shared():
    app = FakeApp()
    window = SettingsWindow(app)
    window.withdraw()
    yield window, app
    window.destroy()


@pytest.fixture
def opened(shared):
    window, app = shared
    app.settings, app.message, app.toggled, app.lessons = Settings(), None, 0, []
    app.engine.status, app.engine.state, app.engine.problem = "off", None, None
    window.refresh()
    return window, app


def every(widget, kind):
    for child in widget.winfo_children():
        if isinstance(child, kind):
            yield child
        yield from every(child, kind)


def test_every_switch_changes_one_setting_and_back(opened):
    window, app = opened
    switches = [s for s in every(window, ctk.CTkSwitch) if s is not window._switch]
    assert len(switches) == 5
    for switch in switches:
        switch.toggle()
        changed = [f.name for f in fields(Settings) if getattr(app.settings, f.name) != f.default]
        assert len(changed) == 1
        switch.toggle()
        assert app.settings == Settings()


def test_every_slider_changes_one_setting_within_sense(opened):
    window, app = opened
    sliders = list(every(window, ctk.CTkSlider))
    assert len(sliders) == 4
    for slider in sliders:
        for value in (slider.cget("from_"), slider.cget("to")):
            slider._command(value)
        changed = [f.name for f in fields(Settings) if getattr(app.settings, f.name) != f.default]
        assert len(changed) == 1 and getattr(app.settings, changed[0]) > 0
        app.settings = Settings()


def test_the_window_shows_saved_settings(opened):
    window, app = opened
    app.settings = Settings(speed=2.0, waves=False, hand="left", camera="1080p FHD Camera", hotkey="Alt+F9")
    window.refresh()
    sliders, menus = list(every(window, ctk.CTkSlider)), [m.get() for m in every(window, ctk.CTkOptionMenu)]
    assert sliders[0].get() == pytest.approx(2.0)
    assert "Left hand" in menus and "1080p FHD Camera" in menus
    assert "Alt+F9" in window._hotkey.cget("text")


def test_defaults_keep_what_was_learned(opened):
    window, app = opened
    app.settings = Settings(speed=2.5, camera="1080p FHD Camera", flick_distance=0.8)
    window._reset()
    assert app.settings == Settings(camera="1080p FHD Camera", flick_distance=0.8)


def test_it_says_what_is_going_on(opened):
    window, app = opened
    window.tick()
    assert window._title.cget("text") == "Wisp is off" and not window._switch.get()
    app.engine.status, app.engine.state = "on", State.SCROLL
    window.tick()
    assert window._title.cget("text") == "Wisp is on" and window._switch.get()
    assert window._detail.cget("text") == "Scrolling."
    app.engine.problem = "The camera is in use."
    window.tick()
    assert window._detail.cget("text") == "The camera is in use."
    assert app.toggled == 0  # showing the state must not change it


def test_every_state_has_words():
    assert {s.value for s in State} <= set(STATES)


def test_the_buttons_start_the_lessons(opened):
    window, app = opened
    for button in every(window, ctk.CTkButton):
        if button.cget("text") == "Start":
            button.invoke()
    assert app.lessons == ["--teach", "--teach-waves"]


def test_the_camera_picture_opens_updates_and_closes(opened):
    window, app = opened
    window.toggle_camera()
    window.update_camera()
    frame = Frame(np.zeros((720, 1280, 3), np.uint8), 0.0, 1)
    app.engine.pipeline = SimpleNamespace(snapshot=lambda: SimpleNamespace(frame=frame, result=None))
    window.update_camera()
    assert window._camera_window._picture.width() > 300
    app.engine.pipeline = None
    window.update_camera()
    window.toggle_camera()
    assert not window.camera_is_shown


def test_all_gestures_are_explained():
    text = str(GESTURES)
    for word in ("Click", "double-click", "Select", "Scroll", "Right-click", "Drag", "desktop", "Pause"):
        assert word in text


def test_the_icon_file_is_up_to_date():
    """If this fails, run: python packaging/make_icon.py"""
    maker = runpy.run_path(str(Path(__file__).parent.parent / "packaging" / "make_icon.py"))
    assert ICON_FILE.read_bytes() == maker["ico_file"]()
