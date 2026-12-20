"""Wisp's window: on and off, settings, the list of gestures, and a small camera picture."""

import tkinter
from dataclasses import replace

import customtkinter as ctk
import cv2

from wisp.debug import draw
from wisp.pictures import ICON_FILE

TEAL, TEAL_DARK = "#0b7f74", "#096a61"  # dark enough for white text
QUIET = ("gray35", "gray65")
PROBLEM = ("#b45309", "#fb923c")
CARD = ("gray95", "gray17")
TABS = ("gray83", "gray25")
FONT = "Segoe UI"
WIDTH, HEIGHT = 520, 640
CAMERA_WIDTH = 384
AUTOMATIC = "Automatic"
CAMERA_OFF = "The camera is off."
HANDS = {"Either hand": "either", "Right hand": "right", "Left hand": "left"}

GESTURES = (
    ("Thumb and index finger", (
        ("Pinch and move", "Move the pointer. Let go to bring your hand back."),
        ("Tap", "Click. Tap twice to double-click."),
        ("Tap, then pinch and move", "Select text, or drag."),
    )),
    ("Thumb and middle finger", (
        ("Pinch and move", "Scroll. Let go while moving to throw the page."),
        ("Tap", "Right-click."),
        ("Hold still, then move", "Drag."),
    )),
    ("Whole hand", (
        ("Wave left or right", "Next or previous desktop."),
        ("Fist for a second, then open", "Pause, or go on."),
    )),
)  # fmt: skip

STATES = {
    None: "Your camera is off.",
    "starting": "Starting the camera.",
    "no hand": "Hold up a hand.",
    "getting ready": "I see a hand.",
    "ready": "Ready.",
    "pinched": "Pinched.",
    "moving": "Moving the pointer.",
    "dragging": "Dragging.",
    "scrolling": "Scrolling.",
    "hand lost": "Lost your hand for a moment.",
    "paused": "Paused. Make a fist for a second, then open it to go on.",
}


class SettingsWindow(ctk.CTk):
    """`app` provides settings, engine, cameras(), apply(), teach() and message."""

    def __init__(self, app):
        super().__init__()
        self._app = app
        self._camera_window = None
        self._refreshers = []  # put the widgets in line with the settings
        self.title("Wisp")
        self.geometry(f"{WIDTH}x{HEIGHT}")
        self.minsize(460, 480)
        self.protocol("WM_DELETE_WINDOW", self._closed)
        self.iconbitmap(ICON_FILE)

        tabs = ctk.CTkTabview(
            self, anchor="nw", fg_color="transparent", text_color=("gray10", "gray95"),
            segmented_button_fg_color=TABS, segmented_button_unselected_color=TABS,
            segmented_button_unselected_hover_color=("gray75", "gray35"),
            segmented_button_selected_color=("#5cc4b8", TEAL), segmented_button_selected_hover_color=("#49b5a8", TEAL_DARK),
        )  # fmt: skip
        tabs.pack(fill="both", expand=True, padx=14, pady=(4, 14))
        self._build_home(tabs.add("Wisp"))
        self._build_settings(tabs.add("Settings"))
        self._build_gestures(tabs.add("Gestures"))
        self.tabs = tabs
        self.refresh()

    # Showing and hiding

    def show(self, tab=None):
        if tab:
            self.tabs.set(tab)
        self.deiconify()
        self.lift()
        self.focus_force()

    def hide(self):
        self.withdraw()

    def _closed(self):
        self.hide()
        self._app.window_closed()

    def refresh(self):
        """Show the current settings."""
        for refresher in self._refreshers:
            refresher()

    def tick(self):
        """Called a few times a second."""
        engine = self._app.engine
        on = engine.status != "off"
        if bool(self._switch.get()) != on:
            (self._switch.select if on else self._switch.deselect)()
        state = "starting" if engine.status == "starting" else engine.state.value if engine.state else None
        problem = engine.problem or self._app.message
        self._title.configure(text="Wisp is on" if on else "Wisp is off")
        self._detail.configure(text=problem or STATES[state], text_color=PROBLEM if problem else QUIET)

    # The camera picture

    def toggle_camera(self):
        if self.camera_is_shown:
            self._camera_window.destroy()
            self._camera_window = None
        else:
            self._camera_window = CameraWindow(self, self._app.engine)

    @property
    def camera_is_shown(self):
        return self._camera_window is not None and self._camera_window.winfo_exists()

    def update_camera(self):
        if self.camera_is_shown:
            self._camera_window.update_picture()

    # Building

    def _build_home(self, tab):
        card = _card(tab)
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(16, 2))
        self._title = ctk.CTkLabel(row, text="", font=(FONT, 22, "bold"), anchor="w")
        self._title.pack(side="left")
        self._switch = ctk.CTkSwitch(row, text="", width=48, progress_color=TEAL, command=self._app.engine.toggle)
        self._switch.pack(side="right")
        self._detail = ctk.CTkLabel(card, text="", font=(FONT, 14), text_color=QUIET, anchor="w", justify="left", wraplength=420)
        self._detail.pack(fill="x", padx=18, pady=(0, 4))
        self._hotkey = _quiet(card, "")
        self._hotkey.pack(fill="x", padx=18, pady=(0, 14))
        self._refreshers.append(lambda: self._hotkey.configure(text=self._hotkey_text()))

        self._camera_button = self._action(
            tab, "See what the camera sees", "A small window that stays on top. Nothing is ever saved.", "Show or hide",
            self.toggle_camera,
        )  # fmt: skip
        self._action(
            tab, "Teach Wisp your fingers", "90 seconds. Helps it tell your index and middle finger apart. "
            "Sit where you normally sit.", "Start", lambda: self._app.teach("--teach"),
        )  # fmt: skip
        self._action(
            tab, "Teach Wisp your waves", "70 seconds. Fits switching desktops to the way you wave.", "Start",
            lambda: self._app.teach("--teach-waves"),
        )  # fmt: skip

    def _hotkey_text(self):
        problem = self._app.hotkey_problem
        return problem or f"{self._app.settings.hotkey} turns Wisp on and off anywhere."

    def _build_settings(self, tab):
        page = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        page.pack(fill="both", expand=True)

        card = _card(page, "Pointer")
        self._slider(card, "Speed", "speed", 0.3, 3)
        self._slider(
            card, "Steadiness", "min_cutoff", 0.3, 3, show=lambda v: 1 / v, store=lambda v: 1 / v,
            help="Higher is calmer, lower follows faster.",
        )  # fmt: skip
        card = _card(page, "Scrolling")
        self._slider(card, "Speed", "scroll_speed", 0.3, 3)
        self._toggle(card, "The page follows your hand", "scroll_natural", "Off scrolls the other way, like a mouse wheel.")
        card = _card(page, "Gestures")
        self._toggle(card, "Wave to switch desktops", "waves")
        self._choice(card, "Waving left shows the", "wave_left", {"Next desktop": "next", "Previous desktop": "previous"})
        self._toggle(card, "A fist pauses", "pause")
        self._slider(card, "Hold before dragging", "drag_hold_ms", 200, 1000, step=50, unit=" ms")
        card = _card(page, "General")
        self._choice(card, "Use", "hand", HANDS)
        self._camera_choice(card)
        self._toggle(card, "Turn on when Wisp starts", "start_on")
        self._toggle(card, "Show a dot by the pointer", "show_dot")
        ctk.CTkButton(
            page, text="Back to the defaults", fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
            hover_color=("gray85", "gray25"), font=(FONT, 13), command=self._reset,
        ).pack(anchor="w", padx=4, pady=(6, 10))  # fmt: skip

    def _build_gestures(self, tab):
        page = ctk.CTkScrollableFrame(tab, fg_color="transparent")
        page.pack(fill="both", expand=True)
        for title, gestures in GESTURES:
            card = _card(page, title)
            for what, effect in gestures:
                ctk.CTkLabel(card, text=what, font=(FONT, 14, "bold"), anchor="w").pack(fill="x", padx=18, pady=(4, 0))
                _quiet(card, effect).pack(fill="x", padx=18, pady=(0, 8))

    def _action(self, parent, title, help, button, command):
        card = _card(parent)
        texts = ctk.CTkFrame(card, fg_color="transparent")
        texts.pack(side="left", fill="x", expand=True, padx=(18, 8), pady=12)
        ctk.CTkLabel(texts, text=title, font=(FONT, 14, "bold"), anchor="w").pack(fill="x")
        _quiet(texts, help, 270).pack(fill="x")
        made = ctk.CTkButton(
            card, text=button, width=110, fg_color=TEAL, hover_color=TEAL_DARK, text_color="white", font=(FONT, 13),
            command=command,
        )  # fmt: skip
        made.pack(side="right", padx=18)
        return made

    def _row(self, card, title, help=None):
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(4, 8))
        texts = ctk.CTkFrame(row, fg_color="transparent")
        texts.pack(side="left")
        ctk.CTkLabel(texts, text=title, font=(FONT, 14), anchor="w").pack(anchor="w")
        if help:
            _quiet(texts, help, 240).pack(anchor="w")
        return row

    def _slider(self, card, title, name, low, high, step=0.05, unit="", show=lambda v: v, store=lambda v: v, help=None):
        row = self._row(card, title, help)
        number = ctk.CTkLabel(row, text="", font=(FONT, 13), width=58, anchor="e")
        number.pack(side="right")

        def write(value):
            number.configure(text=f"{value:.0f}{unit}" if unit else f"{value:.2f}")

        def moved(value):
            value = round(value / step) * step
            write(value)
            self._change(name, round(store(value), 4))

        slider = ctk.CTkSlider(
            row, from_=low, to=high, width=170, button_color=TEAL, button_hover_color=TEAL_DARK, progress_color=TEAL,
            command=moved,
        )  # fmt: skip
        slider.pack(side="right")

        def refresh():
            value = show(getattr(self._app.settings, name))
            slider.set(min(max(value, low), high))
            write(value)

        self._refreshers.append(refresh)
        return slider

    def _toggle(self, card, title, name, help=None):
        switch = ctk.CTkSwitch(
            self._row(card, title, help), text="", width=44, progress_color=TEAL,
            command=lambda: self._change(name, bool(switch.get())),
        )  # fmt: skip
        switch.pack(side="right")
        self._refreshers.append(lambda: (switch.select if getattr(self._app.settings, name) else switch.deselect)())
        return switch

    def _choice(self, card, title, name, options):
        menu = _menu(self._row(card, title), list(options), lambda label: self._change(name, options[label]))
        labels = {value: label for label, value in options.items()}
        self._refreshers.append(lambda: menu.set(labels[getattr(self._app.settings, name)]))

    def _camera_choice(self, card):
        menu = _menu(
            self._row(card, "Camera"), [AUTOMATIC, *self._app.cameras()],
            lambda label: self._change("camera", "" if label == AUTOMATIC else label),
        )  # fmt: skip
        self._refreshers.append(lambda: menu.set(self._app.settings.camera or AUTOMATIC))

    def _change(self, name, value):
        if getattr(self._app.settings, name) != value:
            self._app.apply(replace(self._app.settings, **{name: value}))

    def _reset(self):
        """Back to the defaults, except for what was learned about this person and this computer."""
        kept = ("camera", "hand", "hotkey", "flick_distance", "wave_distance")
        self._app.apply(replace(type(self._app.settings)(), **{n: getattr(self._app.settings, n) for n in kept}))
        self.refresh()


class CameraWindow(ctk.CTkToplevel):
    def __init__(self, parent, engine):
        super().__init__(parent)
        self._engine = engine
        self._seen = None
        self._picture = None
        self.title("Wisp camera")
        self.after(250, lambda: self.iconbitmap(ICON_FILE))  # customtkinter sets its own a little earlier
        self.resizable(False, False)
        self.attributes("-topmost", True)
        self._scale = ctk.ScalingTracker.get_window_scaling(self)
        wide = round(CAMERA_WIDTH * self._scale)
        frame = tkinter.Frame(self, width=wide, height=wide * 9 // 16, bg="black")
        frame.pack_propagate(False)
        frame.pack()
        self._label = tkinter.Label(frame, text=CAMERA_OFF, bg="black", fg="white", font=(FONT, 11), bd=0)
        self._label.pack(expand=True)

    def update_picture(self):
        pipeline = self._engine.pipeline
        snap = pipeline.snapshot() if pipeline else None
        frame = snap.frame if snap else None
        if frame is None:
            if self._seen is not None:
                self._seen = self._picture = None
                self._label.configure(image="", text=CAMERA_OFF)
            return
        if frame.number == self._seen:
            return
        self._seen = frame.number
        height, width = frame.image.shape[:2]
        wanted = round(CAMERA_WIDTH * self._scale)
        small = cv2.resize(frame.image, (wanted, wanted * height // width), interpolation=cv2.INTER_AREA)
        shown = draw(small, snap.result, [])
        self._picture = _photo(self, shown)
        self._label.configure(image=self._picture, text="")


def _photo(master, picture):
    """A Tk picture from a BGR one. It only ever exists in memory."""
    height, width = picture.shape[:2]
    # The simplest format there is, because this happens for every camera frame
    return tkinter.PhotoImage(master=master, data=b"P6 %d %d 255 " % (width, height) + picture[:, :, ::-1].tobytes())


def _card(parent, title=None):
    card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=12)
    card.pack(fill="x", padx=2, pady=(0, 12))
    if title:
        ctk.CTkLabel(card, text=title, font=(FONT, 13, "bold"), text_color=QUIET, anchor="w").pack(fill="x", padx=18, pady=(12, 2))
    return card


def _quiet(parent, text, width=420):
    return ctk.CTkLabel(parent, text=text, font=(FONT, 13), text_color=QUIET, anchor="w", justify="left", wraplength=width)


def _menu(row, values, command):
    menu = ctk.CTkOptionMenu(
        row, values=values, width=190, font=(FONT, 13), dropdown_font=(FONT, 13), fg_color=("gray85", "gray25"),
        button_color=("gray78", "gray30"), button_hover_color=("gray70", "gray35"), text_color=("gray10", "gray90"),
        command=command,
    )  # fmt: skip
    menu.pack(side="right")
    return menu
