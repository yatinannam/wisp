"""What Wisp's window is made of: colours, fonts, controls and small drawings.

People use this window with their hand in the air, where pointing is less exact
than with a mouse. So everything that can be clicked is at least 40 pixels high,
and nothing has to be dragged. Colours are pairs, for light and dark mode.
"""

import tkinter
import tkinter.font
from functools import lru_cache, partial

import customtkinter as ctk
import cv2
import numpy as np

BASE = ("#e4ebe9", "#161c1b")  # the title bar and the strip on the left
PAGE = ("#f3f7f6", "#1e2524")
CARD, CARD_HOVER = ("#ffffff", "#29312f"), ("#eef4f2", "#313b39")
CONTROL, CONTROL_HOVER = ("#e6edeb", "#3a4542"), ("#d8e2df", "#465350")
EDGE = ("#dbe4e1", "#35403d")
INK, QUIET = ("#14201e", "#f1f6f4"), ("#51605c", "#a9b7b3")
TEAL, TEAL_HOVER, ON_TEAL = ("#0b7f74", "#3cc9b9"), ("#096a61", "#63d9cb"), ("#ffffff", "#06231f")
ORANGE, RED = ("#8a4500", "#ffb46b"), ("#b3261e", "#ff9f95")
SKIN = ("#bccac6", "#6b7b77")  # the fingers a gesture does not use
TINTS = {
    "on": ("#daf0ec", "#17403b"), "off": ("#e2e9e7", "#2d3634"),
    "paused": ("#fce9d2", "#453219"), "problem": ("#fbe3e0", "#4a2723"),
}  # fmt: skip
ON_TINTS = {"on": ("#ffffff", "#23574f"), "paused": ("#ffffff", "#5f4727")}  # for a button on top of these

TALL = 40  # the smallest height of anything to click
LARGER = 4  # drawings are made this many times too large and then shrunk, for smooth edges


# Fonts


@lru_cache
def _installed():
    return frozenset(tkinter.font.families())


def font(size, bold=False):
    """Windows 11's own font, or the one from before it. Windows cuts long names short."""
    wanted = "Segoe UI Variable " + ("Display" if size >= 20 else "Text") + (" Semibold" if bold else "")
    if wanted[:31] in _installed():
        return wanted[:31], size
    return ("Segoe UI Semibold" if bold and "Segoe UI Semibold" in _installed() else "Segoe UI"), size


def symbols(size):
    """The font with Windows' own symbols, or None if this computer has none."""
    return next(((name, size) for name in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if name in _installed()), None)


# Controls


class Text(ctk.CTkLabel):
    """Text that breaks into lines to fit the space it gets."""

    def __init__(self, parent, text="", size=13, bold=False, colour=QUIET, **more):
        super().__init__(
            parent, text=text, font=font(size, bold), text_color=colour, anchor="nw", justify="left",
            corner_radius=0, wraplength=120, **{"height": 0, **more},
        )  # fmt: skip

    def _update_dimensions_event(self, event):
        super()._update_dimensions_event(event)
        room = int(self._current_width)
        if room > 1 and room != self.cget("wraplength"):
            self.configure(wraplength=room)


class Button(ctk.CTkButton):
    KINDS = {
        "main": {"fg_color": TEAL, "hover_color": TEAL_HOVER, "text_color": ON_TEAL},
        "plain": {"fg_color": CONTROL, "hover_color": CONTROL_HOVER, "text_color": INK},
        "chosen": {"fg_color": CONTROL, "hover_color": CONTROL_HOVER, "text_color": TEAL_HOVER},
        "bare": {"fg_color": "transparent", "hover_color": CONTROL_HOVER, "text_color": INK},
    }

    def __init__(self, parent, text, command, kind="plain", **more):
        look = {"width": 104, "height": TALL, "corner_radius": 8, "font": font(14, bold=True), **self.KINDS[kind], **more}
        super().__init__(parent, text=text, command=command, border_width=0, text_color_disabled=QUIET, **look)
        works_with_keys(self, self.invoke)

    def use(self, kind):
        self.configure(**self.KINDS[kind])


class Switch(ctk.CTkFrame):
    """Shows on or off. The row around it does the clicking."""

    def __init__(self, parent, command):
        super().__init__(parent, width=46, height=26, corner_radius=13, border_width=2)
        self._knob = ctk.CTkFrame(self, width=16, height=16, corner_radius=8)
        self._command = command
        self._on = None
        self.set(False)

    def get(self):
        return self._on

    def set(self, on):
        if on == self._on:
            return
        self._on = on
        self.configure(fg_color=TEAL if on else CONTROL, border_color=TEAL if on else QUIET)
        self._knob.configure(fg_color=ON_TEAL if on else QUIET)
        self._knob.place(relx=0.7 if on else 0.3, rely=0.5, anchor="center")

    def toggle(self):
        self.set(not self._on)
        self._command()


class Row(ctk.CTkFrame):
    """A title with a line of help on the left, and room for one control on the right."""

    def __init__(self, parent, title, help=None, picture=None):
        super().__init__(parent, fg_color=CARD, corner_radius=8, border_width=1, border_color=EDGE)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1, minsize=self._apply_widget_scaling(64))
        if picture:
            picture(self).grid(row=0, column=0, padx=(10, 0), pady=6)
        words = ctk.CTkFrame(self, fg_color="transparent")
        words.grid(row=0, column=1, sticky="ew", padx=(16, 12), pady=10)
        self.title = Text(words, title, 15, colour=INK)
        self.title.pack(fill="x")
        self.help = Text(words, help or "")
        if help is not None:
            self.help.pack(fill="x", pady=(1, 0))

    def _set_scaling(self, *scaling):
        super()._set_scaling(*scaling)
        self.grid_rowconfigure(0, minsize=self._apply_widget_scaling(64))

    def add(self, control, **place):
        control.grid(**{"row": 0, "column": 2, "padx": (0, 14), "pady": 10, **place})
        return control

    def click_anywhere(self, act):
        clickable(self, act, partial(lighten, self))


class Stepper(ctk.CTkFrame):
    """A number with a large minus and plus. Clicking on the line in between jumps there."""

    def __init__(self, parent, stops, words, command):
        super().__init__(parent, fg_color="transparent")
        self.stops, self._words, self._command = stops, words, command
        self._value = None
        self.less = Button(self, "\u2212", lambda: self.step(-1), width=44, font=font(20))
        self.more = Button(self, "+", lambda: self.step(1), width=44, font=font(20))
        middle = ctk.CTkFrame(self, fg_color="transparent")
        self.label = ctk.CTkLabel(middle, text="", font=font(15, bold=True), text_color=INK, width=88, height=26, cursor="hand2")
        self._line = ctk.CTkProgressBar(middle, width=88, height=6, fg_color=CONTROL_HOVER, progress_color=TEAL, border_width=0)
        for widget in (self.less, middle, self.more):
            widget.pack(side="left", padx=10 if widget is middle else 0)
        self.label.pack()
        self._line.pack(pady=(0, 8))
        for widget in (self.label, self._line):
            for event in ("<Button-1>", "<B1-Motion>"):
                widget.bind(event, self._jump)

    def set(self, value):
        if value == self._value:
            return
        self._value = value
        self.label.configure(text=self._words(value))
        # Every stop is equally far from the next, whatever the numbers are
        self._line.set(np.interp(value, self.stops, np.linspace(0, 1, len(self.stops))))
        self.less.configure(state="normal" if value > self.stops[0] + 1e-3 else "disabled")
        self.more.configure(state="normal" if value < self.stops[-1] - 1e-3 else "disabled")

    def get(self):
        return self._value

    def step(self, way):
        further = [s for s in self.stops[::way] if (s - self._value) * way > 1e-3]
        if further:
            self._choose(further[0])

    def _jump(self, event):
        part = (event.x_root - self._line.winfo_rootx()) / max(self._line.winfo_width(), 1)
        last = len(self.stops) - 1
        self._choose(self.stops[min(max(round(part * last), 0), last)])

    def _choose(self, value):
        if value != self._value:
            self.set(value)
            self._command(value)


class Choice(ctk.CTkFrame):
    """A few answers side by side, one of them chosen."""

    def __init__(self, parent, options, command):
        super().__init__(parent, fg_color=CONTROL, corner_radius=10)
        self._value, self._enabled, self.buttons = None, True, {}
        for i, (label, value) in enumerate(options.items()):
            button = Button(self, label, lambda value=value: command(value), "bare", width=0, corner_radius=7, bg_color=CONTROL)
            button.pack(side="left", padx=(4 if i == 0 else 0, 4), pady=4)
            self.buttons[value] = button

    def get(self):
        return self._value

    def set(self, value, enabled=True):
        if (value, enabled) == (self._value, self._enabled):
            return
        self._value, self._enabled = value, enabled
        for other, button in self.buttons.items():
            button.use("bare" if other != value else "main" if enabled else "plain")
            button.configure(state="normal" if enabled else "disabled")


def clickable(frame, act, hover):
    """The whole frame works like a button. `hover` hears whether the pointer is on it."""

    def on_it(event):
        return f"{frame.winfo_containing(event.x_root, event.y_root)}.".startswith(f"{frame}.")

    def released(event):
        if on_it(event):  # moving away before letting go is how people change their mind
            act()

    works_with_keys(frame, act)
    for widget in (frame, *_inside(frame)):
        if isinstance(widget, (ctk.CTkFrame, ctk.CTkLabel)):
            widget.configure(cursor="hand2")
        if not isinstance(widget, ctk.CTkBaseClass) or isinstance(widget, ctk.CTkFrame):
            bind = widget.bind if isinstance(widget, ctk.CTkFrame) else partial(tkinter.Misc.bind, widget)
            bind("<ButtonRelease-1>", released, "+")
            bind("<Enter>", lambda event: hover(True), "+")
            bind("<Leave>", lambda event: hover(on_it(event)), "+")


def lighten(card, hovered):
    card.configure(fg_color=CARD_HOVER if hovered else CARD)


def works_with_keys(widget, act):
    """Tab reaches this widget, Space and Enter use it, and an edge shows where the keyboard is."""
    usual = widget.cget("border_width"), widget.cget("border_color")

    def show(event):
        here = str(widget.tk.call("focus")) == str(widget)  # and not something inside it
        width, colour = (2, INK) if here else usual
        widget.configure(border_width=width, border_color=colour)
        if here:
            widget.event_generate("<<Reached>>")  # so the window can scroll to it

    def use(event):
        act()
        return "break"

    tkinter.Misc.configure(widget, takefocus=1)
    for key in ("<space>", "<Return>"):
        tkinter.Misc.bind(widget, key, use)
    tkinter.Misc.bind(widget, "<FocusIn>", show)
    tkinter.Misc.bind(widget, "<FocusOut>", show)


def _inside(widget):
    for child in widget.winfo_children():
        yield child
        yield from _inside(child)


# Drawings. Colours are text such as "#0b7f74". Pictures are blue, green, red, as OpenCV likes them.


class _Pen:
    """Draws on a sheet of 100 units across its height, whatever its size in pixels."""

    def __init__(self, width, height, paper, left=0.0):
        self._size = round(width), round(height)
        self._unit, self._left = height * LARGER / 100, left
        self.sheet = np.full((self._size[1] * LARGER, self._size[0] * LARGER, 3), _bgr(paper), np.uint8)

    def line(self, points, width, colour):
        self._stroke(_smooth(points) if len(points) > 2 else points, width, colour)

    def corners(self, points, width, colour):
        self._stroke(points, width, colour)

    def circle(self, x, y, radius, width, colour, start=0, end=360):
        turns = np.radians(np.linspace(start, end, 60))
        self._stroke(np.stack([x + radius * np.cos(turns), y + radius * np.sin(turns)], 1), width, colour)

    def shape(self, points, colour):
        around = _smooth([points[-1], *points, *points[:2]])[14:-15]
        cv2.fillPoly(self.sheet, [self._pixels(around)], _bgr(colour), cv2.LINE_AA, 4)

    def picture(self):
        return cv2.resize(self.sheet, self._size, interpolation=cv2.INTER_AREA)

    def _stroke(self, points, width, colour):
        thick = max(1, round(width * self._unit))
        cv2.polylines(self.sheet, [self._pixels(points)], False, _bgr(colour), thick, cv2.LINE_AA, 4)

    def _pixels(self, points):
        """With four more bits of detail than whole pixels."""
        return np.round((np.asarray(points, float) + (self._left, 0)) * self._unit * 16).astype(np.int32)


def _bgr(colour):
    return tuple(int(colour[i : i + 2], 16) for i in (5, 3, 1))


def _smooth(points):
    """A curve through all the points (Catmull-Rom)."""
    p = np.array([points[0], *points, points[-1]], float)
    t = np.linspace(0, 1, 14, endpoint=False)[:, None]
    parts = [
        0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3)
        for a, b, c, d in zip(p, p[1:], p[2:], p[3:])
    ]
    return np.concatenate([*parts, p[-1:]])


# A right hand, seen the way you see your own. Each finger is a line and its thickness.
_INDEX, _MIDDLE = ([(58, 54), (46, 16)], 11), ([(67, 50), (64, 9)], 11.5)
_RING, _LITTLE = ([(76, 50), (80, 13)], 11), ([(83, 56), (94, 27)], 9.5)
_PALM = [(53, 58), (58, 48), (70, 45), (83, 48), (88, 58), (85, 72), (80, 83), (79, 106), (60, 106), (59, 87), (53, 74)]
_FIST = [(47, 48), (51, 36), (69, 32), (86, 36), (90, 48), (86, 64), (80, 76), (79, 106), (60, 106), (59, 77), (50, 64)]
_TIP = (25, 54)  # where the fingertips meet
_PINCHES = {
    "index": ([_LITTLE, _RING, _MIDDLE], [(60, 56), (50, 36), (36, 33), (25, 48)]),
    "middle": ([_LITTLE, _RING, ([(58, 54), (39, 10)], 11)], [(68, 54), (59, 34), (41, 30), (25, 48)]),
}


def hand(pose, mark, width, height, paper, skin, active, ink):
    """A hand with the fingers that matter in colour, and a mark for what it does."""
    pen = _Pen(width, height, paper, left=32 if pose in _PINCHES or pose == "point" else 8)
    if pose in _PINCHES:
        _pinch(pen, *_PINCHES[pose], paper, skin, active)
    elif pose == "fist":
        _fist(pen, paper, active)
    elif pose == "point":
        _finger(pen, [(56, 50), (50, 8)], 11.5, 1.5, paper, active)
        _fist(pen, paper, skin)
    else:
        _open(pen, paper, active)
    for draw in _MARKS.get(mark, ()):
        draw(pen, ink)
    return pen.picture()


def _finger(pen, points, width, gap, paper, colour):
    """With a gap around it, so it stands out from what is behind it."""
    pen.line(points, width + 2 * gap, paper)
    pen.line(points, width, colour)


def _pinch(pen, others, bent, paper, skin, active):
    thumb = [(64, 84), (50, 79), (36, 71), (25, 60)]
    for points, width in others:
        _finger(pen, points, width, 1.5, paper, skin)
    for points in (bent, thumb):
        pen.line(points, 18, paper)
    pen.shape(_PALM, skin)
    for points in (bent, thumb):
        pen.line(points, 12, active)


def _open(pen, paper, active):
    for points, width in (_LITTLE, _RING, _MIDDLE, _INDEX):
        _finger(pen, points, width, 1.5, paper, active)
    pen.line([(64, 86), (49, 72), (36, 56)], 12, active)
    pen.shape(_PALM, active)


def _fist(pen, paper, active):
    pen.shape(_FIST, active)
    for x, y in ((52, 31), (63, 28), (74, 29), (84.5, 33)):
        _finger(pen, [(x, y), (x, 48)], 10.5, 1.6, paper, active)
    _finger(pen, [(50, 62), (60, 59), (73, 53)], 11.5, 1.6, paper, active)


def _arrows(x, y, reach, way):
    """A line with a head at both ends, along (1, 0) or (0, 1)."""
    (dx, dy), head = way, 6

    def draw(pen, ink):
        pen.corners([(x - dx * reach, y - dy * reach), (x + dx * reach, y + dy * reach)], 3.4, ink)
        for end in (-1, 1):
            tip = x + end * dx * reach, y + end * dy * reach
            back = tip[0] - end * dx * head, tip[1] - end * dy * head
            pen.corners([(back[0] + dy * head, back[1] + dx * head), tip, (back[0] - dy * head, back[1] - dx * head)], 3.4, ink)

    return draw


def _rays(pen, ink):
    for angle in np.radians((138, 180, 222)):
        way = np.array([np.cos(angle), np.sin(angle)])
        pen.corners([_TIP + way * 14, _TIP + way * 25], 3.4, ink)


def _clock(x, y):
    def draw(pen, ink):
        pen.circle(x, y, 12, 3.4, ink)
        pen.corners([(x, y - 7), (x, y), (x + 5, y + 3)], 3.4, ink)

    return draw


def _swings(pen, ink):
    for x, middle in ((53, 180), (89, 0)):
        for radius, spread in ((18, 34), (27, 30)):
            pen.circle(x, 34, radius, 3.4, ink, middle - spread, middle + spread)


_ACROSS, _UP = (1, 0), (0, 1)
_MARKS = {
    "move": (_arrows(-6, 54, 19, _ACROSS), _arrows(-6, 54, 19, _UP)),
    "scroll": (_arrows(-4, 54, 24, _UP),),
    "tap": (_rays,),
    "tap and move": (_rays, _arrows(2, 89, 20, _ACROSS)),
    "press and move": (_arrows(2, 89, 20, _ACROSS),),
    "hold and move": (_clock(-9, 52), _arrows(2, 89, 20, _ACROSS)),
    "hold": (_clock(22, 48),),
    "wave": (_swings,),
}


def ring(look, size, paper, colour, turn=0):
    """Wisp's sign, drawn large. The ring closes when the fingers do."""
    pen = _Pen(size, size, paper)
    closed = look in ("pinched", "moving", "dragging", "scrolling", "problem")
    start, end = (0, 360) if closed else (-25 + turn, 265 + turn)
    pen.circle(50, 50, 38, 12, colour, start, end)
    if look in ("ready", "pinched", "moving"):
        pen.circle(50, 50, 6, 12, colour)
    elif look == "dragging":
        pen.corners([(45, 45), (55, 45), (55, 55), (45, 55), (45, 45)], 10, colour)
    elif look == "scrolling":
        _arrows(50, 50, 16, _UP)(pen, colour)
    elif look == "paused":
        for x in (41, 59):
            pen.corners([(x, 39), (x, 61)], 10, colour)
    elif look == "problem":
        pen.corners([(50, 32), (50, 52)], 9, colour)
        pen.corners([(50, 68), (50, 68.1)], 10, colour)
    return pen.picture()
