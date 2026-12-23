"""Wisp's window: on and off, the gestures, the settings, and a small camera picture."""

import ctypes
import tkinter
from dataclasses import replace
from functools import partial

import customtkinter as ctk
import cv2
import numpy as np

from wisp import widgets as ui
from wisp.config import Settings
from wisp.debug import draw
from wisp.gestures import Look, State
from wisp.pictures import ICON_FILE, LINE, pointer_mark
from wisp.tray import parse_hotkey

WIDTH, HEIGHT = 680, 680
SMALLEST = 480, 560
WIDEST = 820  # of what is on a page
RAIL = 80  # the strip with the three pages
CAMERA_WIDTH = 384
CAMERA_OFF = "The camera is off."
CAPTION_COLOUR = 35  # Windows' name for the colour of the title bar

PAGES = (("Wisp", "Home", "\ue80f"), ("Gestures", "Gestures", "\ued5f"), ("Settings", "Settings", "\ue713"))

# What it does, how to do it, how to draw it, and the setting that can turn it off
GESTURES = (
    ("Thumb and index finger", (
        ("Move the pointer", "Pinch and move. Let go to bring your hand back, like lifting a mouse.", ("index", "move"), None),
        ("Click", "Pinch and let go quickly. Do it twice to double-click.", ("index", "tap"), None),
        ("Select text, or drag", "Click, then pinch again right away and move.", ("index", "tap and move"), None),
    )),
    ("Thumb and middle finger", (
        ("Scroll", "Pinch and move. Let go while moving to throw the page.", ("middle", "scroll"), None),
        ("Right-click", "Pinch and let go quickly.", ("middle", "tap"), None),
        ("Drag", "Pinch, hold still until the dot turns square, then move.", ("middle", "hold and move"), None),
    )),
    ("Whole hand", (
        ("Switch desktops", "Wave an open hand to the left or right.", ("open", "wave"), "waves"),
        ("Pause, or go on", "Make a fist for one to two seconds, then open it.", ("fist", "hold"), "pause"),
    )),
)  # fmt: skip
# The same for people who point with the index finger
WITH_FINGER = {
    "Move the pointer": ("Point with only your index finger. Open your hand to bring it back, like lifting a mouse.", ("point", "move")),
    "Click": ("Pinch and let go quickly. The click lands where you pointed before you pinched.", ("index", "tap")),
    "Select text, or drag": ("Pinch and move.", ("index", "press and move")),
    "Move": ("", ("point", "move")),
}  # fmt: skip
FIRST_GESTURES = (("Move", ("index", "move")), ("Click", ("index", "tap")), ("Scroll", ("middle", "scroll")))
FINGERS = {"index": "Thumb and index finger", "middle": "Thumb and middle finger", "point": "Index finger only"}
DOTS = (
    (State.HOVER, "Ready"), (State.MOVE, "Moving the pointer"), (State.PRESSED, "Letting go clicks"),
    (Look.CLICKED, "Clicked"), (Look.MIDDLE, "Letting go right-clicks"), (State.SCROLL, "Scrolling"),
    (Look.WILL_DRAG, "Moving now would drag"), (State.DRAG, "Dragging"),
)  # fmt: skip
TURNED_OFF = "Turned off in Settings."

# How Wisp's sign looks while the hand does something, and what that is in words
DOING = {
    State.NO_HAND: ("searching", "Hold up a hand where the camera can see it."),
    State.ARMING: ("searching", "I see a hand. Keep it open for a moment."),
    State.HOVER: ("ready", "Ready. Pinch thumb and index finger to move."),
    State.PRESSED: ("pinched", "Index finger. Let go to click, or move."),
    Look.MIDDLE: ("pinched", "Middle finger. Let go to right-click, or move to scroll."),
    Look.WILL_DRAG: ("pinched", "Move now to drag."),
    State.MOVE: ("moving", "Moving the pointer."),
    State.DRAG: ("dragging", "Dragging."),
    State.SCROLL: ("scrolling", "Scrolling."),
    State.LOST: ("searching", "I lost sight of your hand."),
}
COLOURS = {"on": ui.TEAL, "off": ui.QUIET, "paused": ui.ORANGE, "problem": ui.RED}

NORMAL = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.35, 1.5, 1.75, 2.0, 2.5, 3.0)
HOLD_MS = tuple(range(200, 1001, 50))
TAP_MS = (500, 600, 700, 800, 900, 1000, 1150, 1300)
POINTERS = {"A pinch": "pinch", "Your finger": "finger"}
HANDS = {"Left": "left", "Either": "either", "Right": "right"}
DESKTOPS = {"Previous": "previous", "Next": "next"}
ANY_CAMERA = "Let Wisp choose"
MODIFIERS = {"Control": "Ctrl", "Alt": "Alt", "Shift": "Shift", "Win": "Win", "Super": "Win"}
KEY_ORDER = ("Ctrl", "Alt", "Shift", "Win")


def status(engine, hand, teaching=False, pointer="pinch", warning=None):
    """(mood, look, headline, words) for what is going on right now."""
    if teaching:
        return "on", "searching", "Lesson in progress", "Your camera is on for it. Press Esc in the lesson to stop."
    state, problem, ignored = engine.state, engine.problem, engine.ignored_side  # other threads change these
    if problem:
        return "problem", "problem", "Wisp could not start", problem
    if engine.status == "off":
        return "off", "off", "Wisp is off", "Your camera is off too."
    if engine.status == "starting" or state is None:
        return "on", "starting", "Starting", "Opening your camera. This can take a few seconds."
    slow = bool(warning) and warning.startswith("Camera is slow")
    if warning and not (slow and state is State.PAUSED):
        picture = slow or "camera" in warning.lower()
        headline = "The camera is slow" if slow else "No picture from the camera" if picture else "Wisp needs a restart"
        return "paused" if slow else "problem", "problem", headline, warning
    if state is State.PAUSED:
        return "paused", "paused", "Wisp is paused", "Make a fist for a second, then open it to go on."
    if ignored and hand != "either":
        words = f"I see your {ignored} hand, but Wisp is set to your {hand} hand."
        return "on", "searching", f"Waiting for your {hand} hand", words
    look, words = DOING.get(engine.look, DOING[state])
    if state is State.HOVER and pointer == "finger":
        words = "Ready. Point with your index finger to move."
    return "on", look, "Wisp is on", words


class SettingsWindow(ctk.CTk):
    """`app` provides settings, engine, cameras(), apply(), teach(), message and hotkey_problem."""

    def __init__(self, app):
        super().__init__(fg_color=ui.BASE)
        self._app = app
        self._camera_window = None
        self._refreshers = [self._redraw_hands]  # put the controls in line with the settings
        self._hands, self._drawn_for = [], None
        self._shown = self._hotkey_shown = None  # what the home page says right now
        self._told = self._read = None  # the last message from the app, and the last one put away
        self._turn = 0
        self._before_reset = None
        self._held = None  # the keys held down while choosing a hotkey
        self.title("Wisp")
        room = int(self.winfo_screenheight() / self._get_window_scaling()) - 90
        self.geometry(f"{WIDTH}x{min(HEIGHT, room)}")
        self.minsize(SMALLEST[0], min(SMALLEST[1], room))
        self.protocol("WM_DELETE_WINDOW", self._closed)
        self.iconbitmap(ICON_FILE)

        rail = ctk.CTkFrame(self, width=RAIL, fg_color="transparent")
        rail.pack(side="left", fill="y")
        rail.pack_propagate(False)
        # Only the top left corner is round, as in Windows' own apps
        panel = ctk.CTkFrame(
            self, fg_color=ui.PAGE, corner_radius=10, background_corner_colors=(ui.BASE, ui.PAGE, ui.PAGE, ui.PAGE),
        )  # fmt: skip
        panel.pack(side="left", fill="both", expand=True)
        self._pages, self._tabs = {}, {}
        for (name, label, symbol), build in zip(PAGES, (self._build_home, self._build_gestures, self._build_settings)):
            self._tabs[name] = RailButton(rail, label, symbol, lambda name=name: self._open(name))
            self._tabs[name].pack(padx=6, pady=(6, 0))
            self._pages[name] = Page(panel)
            build(self._pages[name])
            ctk.CTkFrame(self._pages[name], height=12, fg_color="transparent").pack()  # air below the last row
        self._open("Wisp")
        self.bind("<Escape>", self._escape)
        self.bind("<KeyPress>", self._key_pressed)
        self.bind("<KeyRelease>", self._key_released)
        self.bind("<FocusOut>", self._focus_lost)
        self.bind("<<Reached>>", self._keep_in_view)
        self.refresh()
        self.tick()

    # Showing and hiding

    def show(self, tab=None):
        if tab:
            self._open(tab)
        self.deiconify()
        self.lift()
        self.focus_force()

    def hide(self):
        self._stop_choosing_hotkey()
        self.withdraw()

    def refresh(self):
        """Show the current settings."""
        for refresher in self._refreshers:
            refresher()

    def tick(self):
        """Called a few times a second, so it only touches what changed."""
        self._show_status()
        self._show_hotkey_hint()
        self._show_message()
        wanted = "Hide" if self.camera_is_shown else "Show"
        if self._camera_button.cget("text") != wanted:
            self._camera_button.configure(text=wanted)

    def _open(self, name):
        for other, page in self._pages.items():
            self._tabs[other].choose(other == name)
            if other != name:
                page.pack_forget()
        self._pages[name].pack(fill="both", expand=True, padx=(16, 0), pady=(8, 0))

    def _closed(self):
        self.hide()
        self._app.window_closed()

    def _escape(self, event):
        if self._held is None:
            self._closed()
        else:
            self._stop_choosing_hotkey()

    def _keep_in_view(self, event):
        """Scroll to what the Tab key reached."""
        page = next((p for p in self._pages.values() if str(event.widget).startswith(f"{p}.")), None)
        if page is not None:
            page.scroll_to(event.widget)

    def _windows_set_titlebar_color(self, color_mode):
        super()._windows_set_titlebar_color(color_mode)
        red, green, blue = (int(self._apply_appearance_mode(ui.BASE)[i : i + 2], 16) for i in (1, 3, 5))
        colour = ctypes.c_int(red | green << 8 | blue << 16)
        window = ctypes.windll.user32.GetParent(self.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(window, CAPTION_COLOUR, ctypes.byref(colour), 4)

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

    # Home

    def _build_home(self, page):
        hero = self._hero = ctk.CTkFrame(page, corner_radius=14, fg_color=ui.CARD)
        hero.pack(fill="x", pady=(8, 8))
        hero.grid_columnconfigure(1, weight=1)
        self._sign = Picture(hero, 104, 104, self._draw_sign)
        self._sign.grid(row=0, column=0, rowspan=3, sticky="n", padx=(20, 0), pady=24)
        self._title = ui.Text(hero, "", 24, bold=True, colour=ui.INK)
        self._title.grid(row=0, column=1, sticky="ew", padx=20, pady=(20, 0))
        self._detail = ui.Text(hero, "", 15, colour=ui.INK, height=42)  # room for two lines, so nothing jumps
        self._detail.grid(row=1, column=1, sticky="ew", padx=20, pady=(2, 0))
        bottom = ctk.CTkFrame(hero, fg_color="transparent")
        bottom.grid(row=2, column=1, sticky="ew", padx=20, pady=(12, 20))
        big = {"width": 124, "height": 46, "font": ui.font(15, bold=True)}
        self._go_on = ui.Button(bottom, "Go on", self._app.go_on, "main", **big)
        self._switch = ui.Button(bottom, "", self._app.toggle, "main", **big)
        self._switch.pack(side="left")
        self._hotkey_hint = ui.Text(bottom, colour=ui.INK)
        self._hotkey_hint.pack(side="left", fill="x", expand=True, padx=(14, 0))
        self._hotkey_problem = ui.Text(hero, colour=ui.RED)

        self._message = ui.Row(page, "", None)
        self._message.title.configure(font=ui.font(14), justify="left")
        self._message.add(ui.Button(self._message, "OK", self._dismiss, width=64))

        self._new_here = ctk.CTkFrame(page, fg_color="transparent")
        self._group(self._new_here, "New here?")
        self._lesson(self._new_here, "Set up Wisp for you", "One minute. It checks your spot and fits Wisp to your hand.", "--setup", "main")
        self._refreshers.append(self._show_new_here)
        self._group(page, "Start with these three")
        self._first_gestures = page.winfo_children()[-1]  # the new setup goes above this
        tiles = ctk.CTkFrame(page, fg_color="transparent")
        tiles.pack(fill="x")
        for i, (label, drawing) in enumerate(FIRST_GESTURES):
            tiles.grid_columnconfigure(i, weight=1, uniform="tiles")
            self._tile(tiles, label, drawing).grid(row=0, column=i, sticky="ew", padx=(2 * i, 4 - 2 * i))

        self._group(page, "If Wisp misreads your hand")
        row = self._row(page, "Camera picture", "See what Wisp sees. No picture is ever saved.")
        self._camera_button = row.add(ui.Button(row, "Show", self.toggle_camera))
        fingers = "90 seconds. It learns to tell your index and middle finger apart."
        self._lesson(page, "Teach Wisp your fingers", fingers, "--teach")
        self._lesson(page, "Teach Wisp your waves", "About a minute. It learns how you wave to switch desktops.", "--teach-waves")
        row = self._row(page, "That was wrong", "Did Wisp do something you did not mean? This keeps your last 20 seconds of hand positions on this computer. No pictures.")
        row.add(ui.Button(row, "Keep", self._app.that_was_wrong))

    def _show_new_here(self):
        if self._app.settings.set_up:
            self._new_here.pack_forget()
        elif not self._new_here.winfo_manager():
            self._new_here.pack(fill="x", before=self._first_gestures)

    def _tile(self, parent, label, drawing):
        """A gesture to begin with. The page with all of them says more."""
        tile = ctk.CTkFrame(parent, fg_color=ui.CARD, corner_radius=8, border_width=1, border_color=ui.EDGE)
        self._hand(tile, label, drawing).pack(pady=(10, 0))
        ctk.CTkLabel(tile, text=label, font=ui.font(14, bold=True), text_color=ui.INK, height=20).pack(pady=(6, 0))
        with_what = ui.Text(tile, "", 12)
        with_what.configure(justify="center", anchor="center")
        with_what.pack(fill="x", padx=8, pady=(0, 10))
        self._refreshers.append(lambda: with_what.configure(text=FINGERS[self._drawing(label, drawing)[0]]))
        ui.clickable(tile, lambda: self._open("Gestures"), partial(ui.lighten, tile))
        return tile

    def _lesson(self, page, title, help, lesson, kind="plain"):
        def start():
            self._app.teach(lesson)
            button.configure(text="Opening", state="disabled")  # it takes a few seconds to appear
            self.after(4000, lambda: button.configure(text="Start", state="normal"))

        row = self._row(page, title, help)
        button = row.add(ui.Button(row, "Start", start, kind))

    def _show_status(self):
        engine = self._app.engine
        self._turn = (self._turn + 45) % 360 if engine.status == "starting" else 0
        settings, teaching = self._app.settings, self._app.teaching
        button = "Try again" if engine.problem else "Turn on" if engine.status == "off" else "Turn off"
        shown = *status(engine, settings.hand, teaching, settings.pointer, self._app.warning), button, self._turn
        if shown == self._shown:
            return
        mood, look, headline, words, button, _ = shown
        new_mood = self._shown is None or (mood, button) != (self._shown[0], self._shown[4])
        self._shown = shown
        self._title.configure(text=headline)
        self._detail.configure(text=words)
        self._sign.redraw()
        self._switch.configure(state="disabled" if self._app.teaching else "normal")
        if look != "paused":
            self._go_on.pack_forget()
        elif not self._go_on.winfo_manager():
            self._go_on.pack(side="left", padx=(0, 8), before=self._switch)
        if new_mood:
            self._hero.configure(fg_color=ui.TINTS[mood])
            self._switch.configure(text=button)
            self._switch.use("plain" if mood in ui.ON_TINTS else "main")
            if mood in ui.ON_TINTS:
                self._switch.configure(fg_color=ui.ON_TINTS[mood])

    def _show_hotkey_hint(self):
        shown = hotkey, problem = self._app.settings.hotkey, self._app.hotkey_problem
        if shown == self._hotkey_shown:
            return
        self._hotkey_shown = shown
        self._hotkey_hint.configure(text="" if problem else f"or press {hotkey}")
        if problem:
            self._hotkey_problem.configure(text=f"{problem} You can change it in Settings.")
            self._hotkey_problem.grid(row=3, column=1, sticky="ew", padx=20, pady=(0, 20))
        else:
            self._hotkey_problem.grid_forget()
        self._show_hotkey()

    def _draw_sign(self, width, height, colour):
        mood, look = self._shown[:2] if self._shown else ("off", "off")
        return ui.ring(look, width, colour(ui.TINTS[mood]), colour(COLOURS[mood]), self._turn)

    def _show_message(self):
        """News from the app, such as how a lesson went, until the person has read it."""
        message = self._app.message
        if message is self._read:  # and not "==", because the next lesson may end with the same words
            message = None
        if message == self._told:
            return
        self._told = message
        if message:
            self._message.title.configure(text=message)
            self._message.pack(fill="x", pady=(0, 4), after=self._hero)
        else:
            self._message.pack_forget()

    def _dismiss(self):
        self._read = self._app.message
        self._show_message()

    # Gestures

    def _build_gestures(self, page):
        tip = ui.Text(page, "Keep your palm towards the camera. The coloured fingers do the work.", 14)
        tip.pack(fill="x", padx=4, pady=(12, 0))
        for title, gestures in GESTURES:
            self._group(page, title)
            for what, how, drawing, setting in gestures:
                self._gesture(page, what, how, drawing, setting)
        self._group(page, "The dot by the pointer")
        ui.Text(page, "White shows what would happen next. Colour shows what is happening.", 14).pack(fill="x", padx=4, pady=(0, 6))
        card = ctk.CTkFrame(page, fg_color=ui.CARD, corner_radius=8, border_width=1, border_color=ui.EDGE)
        card.pack(fill="x", pady=(0, 4))
        card.grid_columnconfigure((1, 3), weight=1)
        for i, (look, words) in enumerate(DOTS):
            Picture(card, LINE, LINE, partial(_dot, look)).grid(row=i // 2, column=i % 2 * 2, padx=(16, 8), pady=9)
            ui.Text(card, words, 14, colour=ui.INK).grid(row=i // 2, column=i % 2 * 2 + 1, sticky="ew", padx=(0, 8))

    def _gesture(self, page, what, how, drawing, setting):
        row = ui.Row(page, what, how, lambda row: self._hand(row, what, drawing))
        row.title.configure(font=ui.font(16, bold=True))
        row.help.configure(font=ui.font(14))
        row.pack(fill="x", pady=(0, 4))

        def refresh():
            off = setting is not None and not getattr(self._app.settings, setting)
            now = WITH_FINGER[what][0] if self._by_finger and what in WITH_FINGER else how
            row.help.configure(text=TURNED_OFF if off else now)
            row.title.configure(text_color=ui.QUIET if off else ui.INK)

        self._refreshers.append(refresh)

    @property
    def _by_finger(self):
        return self._app.settings.pointer == "finger"

    def _drawing(self, what, usual):
        return WITH_FINGER[what][1] if self._by_finger and what in WITH_FINGER else usual

    def _hand(self, parent, what, drawing):
        def paint(width, height, colour):
            paper = parent.cget("fg_color")
            picture = ui.hand(*self._drawing(what, drawing), width, height, *map(colour, (paper, ui.SKIN, ui.TEAL, ui.INK)))
            return picture[:, ::-1] if self._app.settings.hand == "left" else picture

        picture = Picture(parent, 108, 80, paint)
        self._hands.append(picture)
        return picture

    def _redraw_hands(self):
        """Show a left hand to people who only use that one, and the way of pointing they chose."""
        wanted = self._app.settings.hand == "left", self._by_finger
        if wanted != self._drawn_for:
            self._drawn_for = wanted
            for picture in self._hands:
                picture.redraw()

    # Settings

    def _build_settings(self, page):
        card = self._group(page, "Hand and camera")
        self._choice(card, "Hand", "hand", HANDS, "The one Wisp listens to.")
        self._camera_choice(card)
        card = self._group(page, "Pointer")
        self._choice(card, "Move the pointer with", "pointer", POINTERS, "New: point with your index finger, and pinch only to click.")
        self._slider(card, "Pointer speed", lambda: "finger_speed" if self._by_finger else "speed", NORMAL)
        self._slider(
            card, "Steadiness", "min_cutoff", NORMAL, show=lambda v: Settings.min_cutoff / v, store=lambda v: Settings.min_cutoff / v,
            help="Higher is calmer. Lower follows your hand faster.",
        )  # fmt: skip
        self._toggle(card, "Show a dot by the pointer", "show_dot", "Its shape shows what your hand is doing.")
        card = self._group(page, "Scrolling")
        self._slider(card, "Scrolling speed", "scroll_speed", NORMAL)
        self._toggle(card, "The page follows your hand", "scroll_natural", "Off scrolls the other way, like a mouse wheel.")
        card = self._group(page, "Gestures")
        self._slider(
            card, "Time for a click", "tap_max_ms", TAP_MS, words=lambda v: f"{v / 1000:.2g} s",
            help="A pinch held longer than this does not click.",
        )  # fmt: skip
        self._slider(
            card, "Hold before dragging", "drag_hold_ms", HOLD_MS, words=lambda v: f"{v / 1000:.2g} s",
            help="How long to hold your thumb and middle finger still.",
        )  # fmt: skip
        self._toggle(card, "Wave to switch desktops", "waves")
        self._choice(card, "Desktop when you wave left", "wave_left", DESKTOPS, needs="waves")
        self._toggle(card, "Pause with a fist", "pause", "Hold it for a second, then open your hand.")
        card = self._group(page, "Starting and stopping")
        self._hotkey_choice(card)
        self._start_with_windows(card)
        self._toggle(card, "Turn on when Wisp starts", "start_on")
        self._toggle(card, "Keep Wisp up to date", "updates", f"This is Wisp {self._app.version}. Checks GitHub for new versions. Nothing about you is sent.")
        self._kept_positions(card)
        row = self._row(card, "Back to the defaults", "Keeps your hand, camera, hotkey, updates and what you taught Wisp.")
        self._reset_button = row.add(ui.Button(row, "Reset", self._reset_or_undo))

    def _slider(self, card, title, name, stops, words="{:.0%}".format, show=lambda v: v, store=lambda v: v, help=None):
        """`name` is a setting, or a function that says which one it is now."""
        which = name if callable(name) else lambda: name
        row = self._row(card, title, help)
        control = row.add(ui.Stepper(row, stops, words, lambda value: self._change(which(), round(store(value), 4))))
        self._refreshers.append(lambda: control.set(show(getattr(self._app.settings, which()))))

    def _toggle(self, card, title, name, help=None):
        row = self._row(card, title, help)
        state = row.add(ctk.CTkLabel(row, text="", font=ui.font(14), text_color=ui.INK, width=28), padx=(0, 10))
        switch = row.add(ui.Switch(row, lambda: self._change(name, bool(switch.get()))), column=3)
        row.click_anywhere(switch.toggle)

        def refresh():
            on = getattr(self._app.settings, name)
            switch.set(on)
            state.configure(text="On" if on else "Off")

        self._refreshers.append(refresh)

    def _start_with_windows(self, card):
        """Windows keeps this one, not Wisp's settings."""
        startup = self._app.startup
        if not startup.is_possible():
            return
        row = self._row(card, "Start with Windows", "The camera turns on too, unless you turn off the next setting.")
        state = row.add(ctk.CTkLabel(row, text="", font=ui.font(14), text_color=ui.INK, width=28), padx=(0, 10))
        switch = row.add(ui.Switch(row, lambda: change()), column=3)
        row.click_anywhere(switch.toggle)

        def change():
            startup.turn(bool(switch.get()))
            refresh()

        def refresh():
            on = startup.is_on()
            switch.set(on)
            state.configure(text="On" if on else "Off")

        self._refreshers.append(refresh)

    def _kept_positions(self, card):
        row = self._row(card, "Saved hand positions", "")
        button = row.add(ui.Button(row, "Delete", lambda: delete()))
        asked = []

        def delete():
            if asked:
                self._app.delete_recordings()
                refresh()
            else:  # these cannot be brought back
                asked.append(self.after(4000, refresh))
                button.configure(text="Delete all")

        def refresh():
            while asked:
                self.after_cancel(asked.pop())
            count, size = self._app.recordings()
            files = f"{count} file{'s' if count > 1 else ''}, {size / 1e6:.1f} MB. " if count else "None. "
            row.help.configure(text=files + "From the setup, the lessons and \"That was wrong\". Never pictures.")
            button.configure(text="Delete", state="normal" if count else "disabled")

        self._refreshers.append(refresh)

    def _choice(self, card, title, name, options, help=None, needs=None):
        row = self._row(card, title, help)
        control = row.add(ui.Choice(row, options, lambda value: self._change(name, value)))

        def refresh():
            enabled = needs is None or getattr(self._app.settings, needs)
            control.set(getattr(self._app.settings, name), enabled)
            row.title.configure(text_color=ui.INK if enabled else ui.QUIET)

        self._refreshers.append(refresh)

    def _camera_choice(self, card):
        """Opens into a list, because the names are long and there can be many."""
        row = self._row(card, "Camera", "")
        options = {ANY_CAMERA: "", **{name: name for name in self._app.cameras()}}
        cameras = ctk.CTkFrame(row, fg_color="transparent")
        self._camera_buttons = {}
        for label, value in options.items():
            short = label if len(label) <= 40 else f"{label[:38]}..."  # a button has one line
            button = ui.Button(cameras, short, lambda value=value: choose(value), "bare", anchor="w", width=0)
            button.pack(fill="x", pady=(0, 2))
            self._camera_buttons[value] = button

        def open_or_close():
            if cameras.winfo_manager():
                cameras.grid_forget()
            else:
                cameras.grid(row=1, column=0, columnspan=4, sticky="ew", padx=8, pady=(0, 6))
            change.configure(text="Close" if cameras.winfo_manager() else "Change")

        def choose(value):
            self._change("camera", value)
            open_or_close()

        def refresh():
            chosen = self._app.settings.camera
            row.help.configure(text=chosen or ANY_CAMERA)
            for value, button in self._camera_buttons.items():
                button.use("chosen" if value == chosen else "bare")

        self._open_cameras = open_or_close
        change = row.add(ui.Button(row, "Change", open_or_close))
        self._refreshers.append(refresh)

    def _change(self, name, value):
        if getattr(self._app.settings, name) != value:
            self._before_reset = None
            self._app.apply(replace(self._app.settings, **{name: value}))
            self.refresh()

    def _reset(self):
        """Back to the defaults, except for what was learned about this person and this computer."""
        kept = (
            "camera", "hand", "hotkey", "start_on", "updates", "set_up",
            "pinch_close", "pinch_open", "flick_distance", "wave_distance",
        )  # fmt: skip
        self._before_reset = self._app.settings
        self._app.apply(replace(type(self._app.settings)(), **{n: getattr(self._app.settings, n) for n in kept}))
        self.refresh()

    def _reset_or_undo(self):
        """One wrong click should not cost anyone their settings."""
        if self._before_reset is None:
            self._reset()
        else:
            self._app.apply(self._before_reset)
            self._before_reset = None
            self.refresh()

    # The hotkey

    def _hotkey_choice(self, card):
        self._hotkey_row = row = self._row(card, "Hotkey", "")
        self._hotkey = row.add(ctk.CTkLabel(row, text="", font=ui.font(15, bold=True), text_color=ui.INK), padx=(0, 12))
        self._hotkey_button = row.add(ui.Button(row, "Change", self._choose_hotkey), column=3)
        self._refreshers.append(self._show_hotkey)
        self._refreshers.append(lambda: self._reset_button.configure(text="Undo" if self._before_reset else "Reset"))

    def _show_hotkey(self, problem=None):
        choosing = self._held is not None
        problem = problem or (None if choosing else self._app.hotkey_problem)
        usual = "Press the new keys, for example Ctrl+Alt+J." if choosing else "Turns Wisp on and off, whatever you are doing."
        self._hotkey_row.help.configure(text=problem or usual, text_color=ui.RED if problem else ui.QUIET)
        self._hotkey.configure(text="+".join([*self._held, "..."]) if choosing else self._app.settings.hotkey)
        self._hotkey_button.configure(text="Cancel" if choosing else "Change")

    def _choose_hotkey(self):
        self._held = [] if self._held is None else None
        self._show_hotkey()

    def _stop_choosing_hotkey(self):
        if self._held is not None:
            self._choose_hotkey()

    def _key_pressed(self, event):
        if self._held is None:
            return
        modifier = MODIFIERS.get(event.keysym.split("_")[0])
        if modifier:
            self._held = [name for name in KEY_ORDER if name == modifier or name in self._held]
            self._show_hotkey()
        else:
            self._try_hotkey([*self._held, _key_name(event)])

    def _key_released(self, event):
        modifier = MODIFIERS.get(event.keysym.split("_")[0])
        if self._held and modifier in self._held:
            self._held.remove(modifier)
            self._show_hotkey()

    def _focus_lost(self, event):
        """In another window nobody would tell Wisp which keys were let go."""
        if not str(self.tk.call("focus")):
            self._stop_choosing_hotkey()

    def _try_hotkey(self, keys):
        try:
            parse_hotkey("+".join(keys))
            if keys[0] == "Shift" and len(keys) == 2 and len(keys[1]) == 1:
                raise ValueError("Add Ctrl or Alt, because Shift is for typing capital letters.")
        except ValueError as problem:
            self._show_hotkey(str(problem))
            return
        self._held = None
        self._change("hotkey", "+".join(keys))
        self._show_hotkey()

    # Parts

    def _group(self, page, title):
        ui.Text(page, title, 14, bold=True, colour=ui.INK).pack(fill="x", padx=4, pady=(16, 6))
        return page

    def _row(self, card, title, help=None):
        row = ui.Row(card, title, help)
        row.pack(fill="x", pady=(0, 4))
        return row


def _dot(look, width, height, colour):
    """The dot by the pointer, on a card."""
    paper = colour(ui.CARD)
    picture = np.full((height, width, 3), [int(paper[i : i + 2], 16) for i in (5, 3, 1)], np.uint8)
    dot = pointer_mark(look, None, height / LINE)[:height, :width]
    share = dot[:, :, 3:] / 255
    tall, wide = dot.shape[:2]
    picture[:tall, :wide] = dot[:, :, :3] * share + picture[:tall, :wide] * (1 - share)
    return picture


class Page(ctk.CTkScrollableFrame):
    """Scrolls, and only shows a scrollbar when there is something to scroll."""

    def __init__(self, parent):
        super().__init__(parent, fg_color=ui.PAGE, corner_radius=0)
        self._has_bar = None
        self._parent_canvas.configure(yscrollcommand=self._scrolled)
        # Before it is shown, a page would be as wide as its texts, while the texts adapt to the page: an endless loop
        self._parent_canvas.itemconfigure(self._create_window_id, width=self._apply_widget_scaling(WIDTH - RAIL - 30))

    def _fit_frame_dimensions_to_canvas(self, event):
        """As wide as the window, but in a very wide one, stay together in the middle."""
        width = min(event.width, round(self._apply_widget_scaling(WIDEST)))
        self._parent_canvas.itemconfigure(self._create_window_id, width=width)
        self._parent_canvas.coords(self._create_window_id, (event.width - width) // 2, 0)

    def _scrolled(self, first, last):
        needed = float(first) > 0 or float(last) < 1
        if needed != self._has_bar:
            self._has_bar = needed
            # Taking it away in the middle of laying out the page confuses Tk, so it only becomes invisible
            usual, hovered = (ui.CONTROL_HOVER, ui.QUIET) if needed else (ui.PAGE, ui.PAGE)
            self._scrollbar.configure(button_color=usual, button_hover_color=hovered)
        self._scrollbar.set(first, last)

    def scroll_to(self, widget):
        top = widget.winfo_rooty() - self.winfo_rooty()
        seen, tall = self._parent_canvas.canvasy(0), self._parent_canvas.winfo_height()
        if top < seen or top + widget.winfo_height() > seen + tall:
            self._parent_canvas.yview_moveto(max(top - tall // 3, 0) / max(self.winfo_height(), 1))


class RailButton(ctk.CTkFrame):
    """One of the pages: a symbol above its name."""

    def __init__(self, parent, label, symbol, act):
        super().__init__(parent, width=RAIL - 12, height=64, corner_radius=8, fg_color="transparent", border_width=0)
        self.pack_propagate(False)
        self._mark = ctk.CTkFrame(self, width=3, height=26, corner_radius=2, fg_color="transparent")
        self._mark.place(x=1, rely=0.5, anchor="w")
        self._parts = []
        if ui.symbols(20):
            self._parts.append(ctk.CTkLabel(self, text=symbol, font=ui.symbols(20), height=26))
            self._parts[0].pack(pady=(9, 0))
        self._parts.append(ctk.CTkLabel(self, text=label, font=ui.font(12), height=18))
        self._parts[-1].pack(expand=not ui.symbols(20))
        self._chosen = False
        ui.clickable(self, act, self._show)

    def choose(self, chosen):
        self._chosen = chosen
        self._show()

    def _show(self, hovered=False):
        self.configure(fg_color=ui.PAGE if self._chosen else ui.CONTROL_HOVER if hovered else "transparent")
        self._mark.configure(fg_color=ui.TEAL if self._chosen else "transparent")
        for part in self._parts:
            part.configure(text_color=ui.TEAL if self._chosen else ui.INK)


class Picture(ctk.CTkBaseClass):
    """A drawing that follows light and dark mode and the display scaling.

    `paint` gets a width and height in pixels, and a function that picks a colour for the current mode.
    """

    def __init__(self, parent, width, height, paint):
        super().__init__(master=parent, width=width, height=height)
        self._paint = paint
        self._label = tkinter.Label(self, bd=0, padx=0, pady=0)
        self._label.pack()
        self.redraw()

    def redraw(self):
        width, height = (round(self._apply_widget_scaling(side)) for side in (self._desired_width, self._desired_height))
        self._photo = _photo(self, self._paint(width, height, self._apply_appearance_mode))
        self._label.configure(image=self._photo)

    def _draw(self, no_color_updates=False):
        super()._draw(no_color_updates)
        if not no_color_updates:
            self.redraw()

    def _set_scaling(self, *scaling):
        super()._set_scaling(*scaling)
        self.redraw()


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
        self._label = tkinter.Label(frame, text=CAMERA_OFF, bg="black", fg="white", font=(ui.font(11)[0], 11), bd=0)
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


def _key_name(event):
    """Goes by the key itself, because Ctrl and Alt change the letter it types."""
    code = event.keycode
    if ord("0") <= code <= ord("9") or ord("A") <= code <= ord("Z"):
        return chr(code)
    return f"F{code - 0x6F}" if 0x70 <= code <= 0x87 else event.keysym
