import runpy
from dataclasses import replace, fields
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from wisp import widgets as ui
from wisp.app import STOPPED
from wisp.camera import Frame
from wisp.config import Settings
from wisp.gestures import State
from wisp.pictures import ICON_FILE
from wisp.stats import low_light_warning
from wisp.settings_window import GESTURES, PAGES, TURNED_OFF, SettingsWindow, status


class FakeEngine(SimpleNamespace):
    @property
    def look(self):
        return self.state


class FakeApp:
    version = "9.8.7"

    def __init__(self):
        self.settings = Settings()
        self.message = self.hotkey_problem = None
        self.lessons, self.toggled, self.closed = [], 0, 0
        self.went_on, self.kept, self.warning = 0, 2, None
        self.windows = SimpleNamespace(can=False, on=False)
        self.startup = SimpleNamespace(
            is_possible=lambda: self.windows.can, is_on=lambda: self.windows.on,
            turn=lambda on: setattr(self.windows, "on", on),
        )  # fmt: skip
        self.engine = FakeEngine(
            status="off", state=None, problem=None, ignored_side=None, pipeline=None
        )
        self.teaching = False

    def toggle(self):
        self.toggled += 1

    def go_on(self):
        self.went_on += 1

    def that_was_wrong(self):
        self.kept += 1

    def recordings(self):
        return self.kept, self.kept * 600_000

    def delete_recordings(self):
        self.kept = 0

    def cameras(self):
        return ["1080p FHD Camera", "Camera Share"]

    def apply(self, settings):
        self.settings = settings

    def teach(self, lesson):
        self.lessons.append(lesson)

    def window_closed(self):
        self.closed += 1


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
    app.settings, app.message, app.hotkey_problem = Settings(), None, None
    app.toggled, app.closed, app.lessons, app.teaching = 0, 0, [], False
    app.went_on, app.kept, app.warning = 0, 2, None
    app.engine.status, app.engine.state, app.engine.problem, app.engine.ignored_side = "off", None, None, None
    window._held = window._before_reset = None
    window.refresh()
    window.tick()
    return window, app


def every(widget, kind):
    for child in widget.winfo_children():
        if isinstance(child, kind):
            yield child
        yield from every(child, kind)


def changed(settings):
    return [f.name for f in fields(Settings) if getattr(settings, f.name) != f.default]


def key(name, code=0):
    return SimpleNamespace(keysym=name, keycode=code)


# Settings


def test_every_switch_changes_one_setting_and_back(opened):
    window, app = opened
    switches = list(every(window, ui.Switch))
    assert len(switches) == 6
    for switch in switches:
        switch.toggle()
        assert len(changed(app.settings)) == 1
        switch.toggle()
        assert app.settings == Settings()


def test_every_number_changes_one_setting_within_sense(opened):
    window, app = opened
    steppers = list(every(window, ui.Stepper))
    assert len(steppers) == 5
    for stepper in steppers:
        for button, end in ((stepper.less, stepper.stops[0]), (stepper.more, stepper.stops[-1])):
            for _ in stepper.stops:
                button.invoke()
            assert stepper.get() == pytest.approx(end, abs=0.001)
            assert len(changed(app.settings)) == 1 and getattr(app.settings, changed(app.settings)[0]) > 0
        app.settings = Settings()
        window.refresh()


def test_every_choice_can_be_made(opened):
    window, app = opened
    for choice, name in zip(every(window, ui.Choice), ("hand", "pointer", "wave_left"), strict=True):
        for value, button in choice.buttons.items():
            button.invoke()
            assert getattr(app.settings, name) == value == choice.get()


def test_pointing_with_the_finger_has_its_own_words_and_speed(opened):
    window, app = opened
    texts = lambda: " ".join(t.cget("text") for t in every(window._pages["Gestures"], ui.Text))  # noqa: E731
    assert "only your index finger" not in texts() and "again right away" in texts()
    before = window._hands[0]._photo
    window._change("pointer", "finger")
    assert "only your index finger" in texts() and "again right away" not in texts()
    assert window._hands[0]._photo is not before
    speed = next(every(window._pages["Settings"], ui.Stepper))
    speed.more.invoke()
    assert app.settings.finger_speed > 1 and app.settings.speed == 1
    window._change("pointer", "pinch")
    assert speed.get() == 1
    app.engine.status, app.engine.state = "on", State.HOVER
    assert "Pinch thumb" in status(app.engine, "either")[3]
    assert "Point with" in status(app.engine, "either", pointer="finger")[3]


def test_choosing_a_camera(opened):
    window, app = opened
    window._open_cameras()
    window._camera_buttons["Camera Share"].invoke()
    assert app.settings == Settings(camera="Camera Share")
    window._open_cameras()
    window._camera_buttons[""].invoke()
    assert app.settings == Settings()


def test_the_window_shows_saved_settings(opened):
    window, app = opened
    app.settings = Settings(speed=2.0, min_cutoff=0.25, waves=False, hand="left", camera="Camera Share", hotkey="Alt+F9")
    window.refresh()
    window.tick()
    assert [s.label.cget("text") for s in every(window, ui.Stepper)] == ["200%", "200%", "100%", "0.8 s", "0.5 s"]
    assert next(every(window, ui.Choice)).get() == "left"
    assert [s.get() for s in every(window, ui.Switch)] == [True, True, False, True, True, True]
    texts = [t.cget("text") for t in every(window, ui.Text)]
    assert "Camera Share" in texts and "or press Alt+F9" in texts
    assert window._hotkey.cget("text") == "Alt+F9"


def test_a_setting_without_effect_cannot_be_changed(opened):
    window, app = opened
    window._change("waves", False)
    direction = list(every(window, ui.Choice))[-1]
    direction.buttons["previous"].invoke()
    assert app.settings == Settings(waves=False)
    window._change("waves", True)
    direction.buttons["previous"].invoke()
    assert app.settings == Settings(wave_left="previous")


def test_defaults_keep_what_was_learned(opened):
    window, app = opened
    app.settings = Settings(speed=2.5, camera="1080p FHD Camera", flick_distance=0.8)
    window._reset()
    assert app.settings == Settings(camera="1080p FHD Camera", flick_distance=0.8)


def test_defaults_keep_the_setup_and_never_turn_updates_back_on(opened):
    window, app = opened
    app.settings = before = Settings(set_up=True, pinch_close=0.31, pinch_open=0.41, updates=False, start_on=False)
    window._reset()
    assert app.settings == before


def test_going_back_to_the_defaults_can_be_undone(opened):
    window, app = opened
    app.settings = before = Settings(speed=2.5, waves=False)
    window._reset_button.invoke()
    assert app.settings == Settings() and window._reset_button.cget("text") == "Undo"
    window._reset_button.invoke()
    assert app.settings == before and window._reset_button.cget("text") == "Reset"
    window._reset_button.invoke()
    window._change("speed", 1.5)  # from here on, going back would lose something
    assert window._reset_button.cget("text") == "Reset"


# The hotkey


def test_choosing_a_hotkey(opened):
    window, app = opened
    window._hotkey_button.invoke()
    for pressed in (key("Alt_L"), key("Control_L")):
        window._key_pressed(pressed)
    assert window._hotkey.cget("text") == "Ctrl+Alt+..."
    window._key_released(key("Alt_L"))
    window._key_pressed(key("F9", 0x78))
    assert app.settings == Settings(hotkey="Ctrl+F9") and window._hotkey.cget("text") == "Ctrl+F9"
    window._key_pressed(key("j", 0x4A))  # typing means nothing once it is chosen
    assert app.settings.hotkey == "Ctrl+F9"


@pytest.mark.parametrize("keys", [[key("j", 0x4A)], [key("Control_L"), key("Left", 0x25)], [key("Shift_L"), key("J", 0x4A)]])
def test_a_hotkey_that_cannot_work_is_explained(opened, keys):
    window, app = opened
    usual = window._hotkey_row.help.cget("text")
    window._hotkey_button.invoke()
    asking = window._hotkey_row.help.cget("text")
    for pressed in keys:
        window._key_pressed(pressed)
    assert window._hotkey_row.help.cget("text") not in (usual, asking)
    assert app.settings == Settings()
    window._escape(None)  # only stops asking
    assert window._hotkey_row.help.cget("text") == usual and app.closed == 0


def test_a_hotkey_taken_by_another_program_is_shown(opened):
    window, app = opened
    app.hotkey_problem = "Another program already uses Ctrl+Alt+H."
    window.tick()
    for label in (window._hotkey_problem, window._hotkey_row.help):
        assert app.hotkey_problem in label.cget("text")
    assert window._hotkey_problem.winfo_manager()
    app.hotkey_problem = None
    window.tick()
    assert not window._hotkey_problem.winfo_manager()


# What is going on


def test_it_says_what_is_going_on(opened):
    window, app = opened
    assert window._title.cget("text") == "Wisp is off" and window._switch.cget("text") == "Turn on"
    app.engine.status, app.engine.state = "on", State.SCROLL
    window.tick()
    assert window._title.cget("text") == "Wisp is on" and window._switch.cget("text") == "Turn off"
    assert window._detail.cget("text") == "Scrolling."
    app.engine.state = State.PAUSED
    window.tick()
    assert window._title.cget("text") == "Wisp is paused"
    app.engine.status, app.engine.state, app.engine.problem = "off", None, "The camera is in use."
    window.tick()
    assert window._detail.cget("text") == "The camera is in use." and window._switch.cget("text") == "Try again"
    assert app.toggled == 0  # showing the state must not change it
    window._switch.invoke()
    assert app.toggled == 1


def test_every_state_has_words(opened):
    _, app = opened
    for engine_status, states in (("off", [None]), ("starting", [None, *State]), ("on", [None, *State])):
        for state in states:
            app.engine.status, app.engine.state = engine_status, state
            mood, look, headline, words = status(app.engine, "either")
            assert mood in ui.TINTS and look and headline and words
            assert ui.ring(look, 40, "#ffffff", "#000000").min() == 0


def test_the_window_admits_that_a_lesson_uses_the_camera(opened):
    window, app = opened
    app.teaching = True
    window.tick()
    assert "lesson" in window._title.cget("text").lower()
    assert "camera is on" in window._detail.cget("text")
    assert window._switch.cget("state") == "disabled"
    app.teaching = False
    window.tick()
    assert window._title.cget("text") == "Wisp is off" and window._switch.cget("state") == "normal"


def test_an_ignored_hand_is_explained(opened):
    window, app = opened
    app.settings = Settings(hand="right")
    app.engine.status, app.engine.state, app.engine.ignored_side = "on", State.NO_HAND, "left"
    window.tick()
    assert window._detail.cget("text") == "I see your left hand, but Wisp is set to your right hand."


def test_a_message_stays_until_it_is_put_away(opened):
    window, app = opened
    app.message = "Stopped. Nothing was changed."
    window.tick()
    assert window._message.title.cget("text") == app.message and window._message.winfo_manager()
    window._dismiss()
    window.tick()
    assert not window._message.winfo_manager()
    app.message = "".join(["Stopped. ", "Nothing was changed."])  # the next lesson ends in the same way
    window.tick()
    assert window._message.winfo_manager()


def test_the_buttons_start_the_lessons(opened):
    window, app = opened
    for button in every(window, ui.Button):
        if button.cget("text") == "Start":
            button.invoke()
            button.invoke()  # in doubt whether the first click worked
    assert app.lessons == ["--setup", "--teach", "--teach-waves"]


def test_the_setup_is_offered_until_it_is_done(opened):
    window, app = opened
    assert window._new_here.winfo_manager()
    app.settings = replace(app.settings, set_up=True)
    window.refresh()
    assert not window._new_here.winfo_manager()
    app.settings = replace(app.settings, set_up=False)
    window.refresh()
    assert window._new_here.winfo_manager()


# The window itself


def test_the_names_the_app_uses_open_the_pages(opened):
    window, _ = opened
    for name in ("Settings", "Gestures", "Wisp"):
        window._open(name)
        assert [n for n, page in window._pages.items() if page._parent_frame.winfo_manager()] == [name]
    assert {name for name, *_ in PAGES} == {"Wisp", "Settings", "Gestures"}


def test_escape_closes_the_window(opened):
    window, app = opened
    window._escape(None)
    assert app.closed == 1


def test_everything_to_click_is_large(opened):
    """People point at this window with their hand in the air."""
    window, _ = opened
    assert all(button.cget("height") >= ui.TALL for button in every(window, ui.Button))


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


def button(window, text):
    return next(b for b in every(window, ui.Button) if b.cget("text") == text)


def test_a_paused_wisp_can_go_on_from_the_window(opened):
    window, app = opened
    app.engine.status, app.engine.state = "on", State.HOVER
    window.tick()
    assert not window._go_on.winfo_manager()
    app.engine.state = State.PAUSED
    window.tick()
    assert window._go_on.winfo_manager() and window._switch.cget("text") == "Turn off"
    window._go_on.invoke()
    assert app.went_on == 1 and app.toggled == 0
    app.engine.state = State.HOVER
    window.tick()
    assert not window._go_on.winfo_manager()


@pytest.mark.parametrize(
    ("warning", "headline"),
    [
        (low_light_warning(12, 60), "The camera is slow"), (low_light_warning(0, 60), "No picture from the camera"),
        ("Camera lost. Trying to reconnect.", "No picture from the camera"), (STOPPED, "Wisp needs a restart"),
    ],
)  # fmt: skip
def test_the_window_never_says_all_is_well_when_it_is_not(opened, warning, headline):
    window, app = opened
    app.engine.status, app.engine.state, app.warning = "on", State.NO_HAND, warning
    window.tick()
    assert window._title.cget("text") == headline and window._detail.cget("text") == warning
    assert window._switch.cget("text") == "Turn off"  # it is on
    app.warning = None
    window.tick()
    assert window._title.cget("text") == "Wisp is on"


def test_a_slow_camera_does_not_hide_the_pause(opened):
    window, app = opened
    app.engine.status, app.engine.state, app.warning = "on", State.PAUSED, low_light_warning(15, 60)
    window.tick()
    assert window._title.cget("text") == "Wisp is paused" and window._go_on.winfo_manager()


def test_saved_positions_are_only_deleted_after_a_second_press(opened):
    window, app = opened
    button(window, "Keep").invoke()
    window.refresh()
    assert app.kept == 3
    button(window, "Delete").invoke()
    assert app.kept == 3
    button(window, "Delete all").invoke()
    assert app.kept == 0
    assert button(window, "Delete").cget("state") == "disabled"


def test_starting_with_windows():
    app = FakeApp()
    app.windows.can = True
    window = SettingsWindow(app)
    window.withdraw()
    try:
        row = next(r for r in every(window, ui.Row) if r.title.cget("text") == "Start with Windows")
        next(every(row, ui.Switch)).toggle()
        assert app.windows.on
        next(every(row, ui.Switch)).toggle()
        assert not app.windows.on
    finally:
        window.destroy()


def test_the_version_is_shown(opened):
    window, _ = opened
    assert any("Wisp 9.8.7" in t.cget("text") for t in every(window._pages["Settings"], ui.Text))


def test_all_gestures_are_explained():
    text = str(GESTURES)
    for word in ("Click", "double-click", "Select", "Scroll", "Right-click", "Drag", "desktop", "Pause"):
        assert word in text


def test_a_gesture_that_is_turned_off_says_so(opened):
    window, _ = opened
    texts = lambda: [t.cget("text") for t in every(window._pages["Gestures"], ui.Text)]  # noqa: E731
    assert TURNED_OFF not in texts()
    window._change("waves", False)
    assert texts().count(TURNED_OFF) == 1


def test_people_who_use_their_left_hand_see_one(opened):
    window, _ = opened
    before = window._hands[0]._photo
    window._change("hand", "right")
    assert window._hands[0]._photo is before
    window._change("hand", "left")
    assert window._hands[0]._photo is not before


def test_the_icon_file_is_up_to_date():
    """If this fails, run: python packaging/make_icon.py"""
    maker = runpy.run_path(str(Path(__file__).parent.parent / "packaging" / "make_icon.py"))
    assert ICON_FILE.read_bytes() == maker["ico_file"]()
