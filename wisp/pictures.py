"""Draws Wisp's own small pictures: the icon, and the dot by the pointer with its messages.

Shapes are drawn larger and then shrunk, and labels from each pixel's distance to their edge, for smooth edges.
Pictures are BGRA. Colours are also told apart by shape, for people who cannot see the difference.
"""

import os
from pathlib import Path

import cv2
import numpy as np

from wisp.gestures import Look, State

# Blue, green, red
TEAL, ORANGE, BLUE, WHITE, GREY = (166, 184, 20), (22, 115, 249), (246, 130, 59), (255, 255, 255), (150, 150, 150)
RED = (149, 159, 255)
# For the icon on a light taskbar. The colours above are too faint there: 2.2 to 1, and 3 is needed.
DARK_TEAL, DARK_ORANGE, DARK_RED, DARK_GREY = (116, 127, 11), (0, 69, 138), (30, 38, 179), (92, 96, 81)
DARK = (27, 28, 22)  # the dark of the settings window, for the edge of the dot and behind messages
RIM = (58, 60, 54)  # a lighter line around messages, so they also stand out on dark windows
LARGER = 4
# Sizes in pixels at 100% display scaling
LINE = 26  # a line of a message, and the square the dot sits in
REACH = 7.5  # no dot reaches further than this from its middle
EDGE = 1.3  # the dark edge around each dot
TEXT_SIZE = 14
PAD = 12  # between the words and the round ends of a message
AFTER_DOT = 25  # where the words start when a dot is in front of them
TEXT_WIDTH = 260  # longer messages are split into two lines
FONTS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
FONT_FILES = ("SegUIVar.ttf", "seguisb.ttf", "segoeui.ttf")  # Windows 11 first, then Windows 10
WEIGHT = 600  # semibold, where the font has weights
ICON_FILE = Path(__file__).parent / "wisp.ico"  # made by packaging/make_icon.py
DOT_COLOURS = {
    State.MOVE: TEAL, State.DRAG: ORANGE, State.SCROLL: BLUE, State.PAUSED: ORANGE,
    Look.CLICKED: TEAL, Look.RIGHT_CLICKED: BLUE,
}  # fmt: skip
NOTHING = (None, State.NO_HAND, State.ARMING, State.LOST)
_font = None


def icon(size, status, on_light=False):
    """A ring that is nearly closed around a dot, like two fingertips about to meet. Darker for a light taskbar."""
    colour = {"on": 0, "starting": 0, "paused": 1, "problem": 2}.get(status, 3)
    colour = ((DARK_TEAL, DARK_ORANGE, DARK_RED, DARK_GREY) if on_light else (TEAL, ORANGE, RED, GREY))[colour]
    big = size * LARGER
    picture = np.zeros((big, big, 4), np.uint8)
    middle, radius, line = big // 2, int(big * 0.36), int(big * 0.15)
    cv2.ellipse(picture, (middle, middle), (radius, radius), -60, 35, 325, (*colour, 255), line, cv2.LINE_AA)
    if status == "paused":
        for side in (-1, 1):
            x = middle + side * int(big * 0.085)
            cv2.line(picture, (x, int(big * 0.42)), (x, int(big * 0.58)), (*colour, 255), int(big * 0.09), cv2.LINE_AA)
    elif status == "problem":
        cv2.line(picture, (middle, int(big * 0.37)), (middle, int(big * 0.51)), (*colour, 255), int(big * 0.1), cv2.LINE_AA)
        cv2.circle(picture, (middle, int(big * 0.66)), int(big * 0.055), (*colour, 255), -1, cv2.LINE_AA)
    elif status != "off":
        cv2.circle(picture, (middle, middle), int(big * 0.12), (*colour, 255), -1, cv2.LINE_AA)
    return _shrink(picture, size, size)


def pointer_mark(state, notice, scale=1.0):
    """What to show by the pointer, or None for nothing, for a picture below and to the right of the pointer."""
    return pointer_mark_at(state, notice, scale, (1, 1))


def pointer_mark_at(state, notice, scale, side):
    """The same for any side of the pointer. `side` is (1, 1) for below right, (-1, -1) for above left.

    The dot is in the middle of a square of `square(scale)` pixels, in the corner nearest the pointer. A message is
    a dark label that starts around the dot and grows away from the pointer, so the two read as one thing.
    """
    dot = None if state in NOTHING else _dot(state, scale)
    if not notice:
        return dot
    picture = _label(notice, scale, dot is not None, side[0] < 0)
    if dot is not None:
        size = dot.shape[0]
        left, top = (0 if side[0] > 0 else picture.shape[1] - size), (0 if side[1] > 0 else picture.shape[0] - size)
        _paint(picture, dot, left, top)
    return picture


def square(scale):
    return round(LINE * scale)


def _dot(state, scale):
    size = square(scale)
    big = size * (LARGER if scale < 2 else 2)  # large dots need less smoothing, and would take long
    picture = np.zeros((big, big, 4), np.uint8)
    c, unit = big // 2, big / LINE

    def shape(colour, grow):
        colour, thick = (*colour, 255), lambda width: int((width + 2 * grow) * unit)
        if state is State.HOVER:  # a ring, open in the middle: the fingers are apart
            cv2.circle(picture, (c, c), int(4.5 * unit), colour, thick(1.9), cv2.LINE_AA)
        elif state in (Look.CLICKED, Look.RIGHT_CLICKED):  # a ring around a small dot, or a small bar
            cv2.circle(picture, (c, c), int(5.4 * unit), colour, thick(1.5), cv2.LINE_AA)
            reach = 0 if state is Look.CLICKED else int(1.2 * unit)
            cv2.line(picture, (c, c - reach), (c, c + reach), colour, thick(3.2), cv2.LINE_AA)
        elif state is State.PRESSED:  # the ring closes to a smaller dot: the fingers meet
            cv2.circle(picture, (c, c), int((3.6 + grow) * unit), colour, -1, cv2.LINE_AA)
        elif state in (State.DRAG, Look.WILL_DRAG):
            r = int((3.9 + grow) * unit)
            cv2.rectangle(picture, (c - r, c - r), (c + r, c + r), colour, -1, cv2.LINE_AA)
        elif state in (State.SCROLL, Look.MIDDLE):
            reach = int(3.2 * unit)
            cv2.line(picture, (c, c - reach), (c, c + reach), colour, thick(5), cv2.LINE_AA)
        elif state is State.PAUSED:
            for x in (c - int(2.7 * unit), c + int(2.7 * unit)):
                cv2.line(picture, (x, c - int(3 * unit)), (x, c + int(3 * unit)), colour, thick(2.8), cv2.LINE_AA)
        else:
            cv2.circle(picture, (c, c), int((4.9 + grow) * unit), colour, -1, cv2.LINE_AA)

    shape(DARK, EDGE)  # an edge, so it shows on any background
    shape(DOT_COLOURS.get(state, WHITE), 0)  # white: not decided yet
    return _shrink(picture, size, size)


def _label(text, scale, after_dot, to_left):
    """Words on a dark label with round ends. A dot fits in either round end of the first or last line."""
    font, size = _text_font(), round(TEXT_SIZE * scale)
    lines = _split(text, font, size, TEXT_WIDTH * scale)
    line, step = square(scale), round(TEXT_SIZE * 1.3 * scale)
    start, pad = round((AFTER_DOT if after_dot else PAD) * scale), round(PAD * scale)
    width = start + max(_width(part, font, size) for part in lines) + pad
    height = line + step * (len(lines) - 1)
    picture = _rounded(width, height, line / 2, max(1, round(scale)))
    letters = np.zeros((height, width), np.uint8)
    left = pad if to_left else start
    for n, part in enumerate(lines):
        baseline = round(line / 2 + 0.35 * size) + n * step  # the middle of the capitals on the middle of the line
        cv2.putText(letters, part, (left, baseline), 255, font, size, WEIGHT)
    colour = picture[:, :, :3]
    colour += ((255 - colour) * letters[:, :, None].astype(np.uint16) // 255).astype(np.uint8)  # white words
    return picture


def _rounded(width, height, radius, rim):
    """A label shape with a lighter rim `rim` pixels wide inside its edge, drawn from each pixel's distance to it."""
    rows, columns = np.arange(height, dtype=np.float32)[:, None], np.arange(width, dtype=np.float32)
    across = np.abs(columns + 0.5 - width / 2) - (width / 2 - radius)
    down = np.abs(rows + 0.5 - height / 2) - (height / 2 - radius)
    outside = np.sqrt(np.maximum(across, 0) ** 2 + np.maximum(down, 0) ** 2) + np.minimum(np.maximum(across, down), 0)
    outside -= radius
    picture = np.empty((height, width, 4), np.uint8)
    picture[:, :, :3] = DARK
    picture[:, :, 3] = np.clip(0.5 - outside, 0, 1) * 255 + 0.5
    edge = outside > -rim - 0.5
    lighter = np.clip(outside[edge] + rim + 0.5, 0, 1)[:, None]
    picture[edge, :3] = np.array(DARK) * (1 - lighter) + np.array(RIM) * lighter + 0.5
    return picture


def _split(text, font, size, widest):
    """One line, or two of about equal length. A break after a full stop is kept if both halves fit."""
    words = text.split(" ")
    if _width(text, font, size) <= widest or len(words) < 2:
        return [text]
    halves = [(" ".join(words[:n]), " ".join(words[n:])) for n in range(1, len(words))]
    longest = {pair: max(_width(part, font, size) for part in pair) for pair in halves}
    for pair in halves:
        if pair[0].endswith((".", "!", "?", ":")) and longest[pair] <= widest:
            return list(pair)
    return list(min(halves, key=longest.get))


def _width(text, font, size):
    return cv2.getTextSize((0, 0), text, (0, 0), font, size, WEIGHT)[2]


def _paint(picture, part, left, top):
    """Lays a picture over another."""
    height, width = part.shape[:2]
    below = picture[top : top + height, left : left + width].astype(np.float32)
    above = part.astype(np.float32)
    a, b = above[:, :, 3:] / 255, below[:, :, 3:] / 255
    alpha = a + b * (1 - a)
    colour = (above[:, :, :3] * a + below[:, :, :3] * b * (1 - a)) / np.maximum(alpha, 1e-3)
    both = np.concatenate([colour, alpha * 255], axis=2)
    picture[top : top + height, left : left + width] = both.round().astype(np.uint8)


def _text_font():
    global _font
    if _font is None:
        found = [FONTS / name for name in FONT_FILES if (FONTS / name).exists()]
        _font = cv2.FontFace(str(found[0])) if found else cv2.FontFace("sans")
    return _font


def _shrink(picture, width, height):
    """Shrink without dark fringes, by weighting each colour with how solid it is."""
    solid = picture[:, :, 3:].astype(np.float32) / 255
    weighted = np.concatenate([picture[:, :, :3] * solid, solid * 255], axis=2)
    small = cv2.resize(weighted, (width, height), interpolation=cv2.INTER_AREA)
    colour = small[:, :, :3] / np.maximum(small[:, :, 3:] / 255, 1e-3)
    return np.concatenate([np.clip(colour, 0, 255), small[:, :, 3:]], axis=2).astype(np.uint8)
