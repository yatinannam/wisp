"""Draws Wisp's own small pictures: the icon, and the dot by the pointer with its messages.

Everything is drawn four times too large and then shrunk, which gives smooth edges.
Pictures are BGRA. Colours are also told apart by shape, for people who cannot see the difference.
"""

import os
from pathlib import Path

import cv2
import numpy as np

from wisp.gestures import State

# Blue, green, red
TEAL, ORANGE, BLUE, WHITE, GREY = (166, 184, 20), (22, 115, 249), (246, 130, 59), (255, 255, 255), (150, 150, 150)
DARK = (32, 28, 24)
LARGER = 4
DOT = 22  # size of the square the dot is drawn in, in pixels at 100% display scaling
FONT_FILE = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"
TEXT_SIZE = 15
ICON_FILE = Path(__file__).parent / "wisp.ico"  # made by packaging/make_icon.py
_font = None


def icon(size, status):
    """A ring that is nearly closed around a dot, like two fingertips about to meet."""
    colour = {"on": TEAL, "starting": TEAL, "paused": ORANGE}.get(status, GREY)
    big = size * LARGER
    picture = np.zeros((big, big, 4), np.uint8)
    middle, radius, line = big // 2, int(big * 0.36), int(big * 0.15)
    cv2.ellipse(picture, (middle, middle), (radius, radius), -60, 35, 325, (*colour, 255), line, cv2.LINE_AA)
    if status == "paused":
        for side in (-1, 1):
            x = middle + side * int(big * 0.085)
            cv2.line(picture, (x, int(big * 0.42)), (x, int(big * 0.58)), (*colour, 255), int(big * 0.09), cv2.LINE_AA)
    elif status != "off":
        cv2.circle(picture, (middle, middle), int(big * 0.12), (*colour, 255), -1, cv2.LINE_AA)
    return _shrink(picture, size, size)


def pointer_mark(state, notice, scale=1.0):
    """What to show by the pointer, or None for nothing."""
    dot = _dot(state, scale) if state not in (None, State.NO_HAND, State.ARMING, State.LOST) else None
    text = _message(notice, scale) if notice else None
    if dot is None or text is None:
        return dot if text is None else text
    height, width = max(dot.shape[0], text.shape[0]), dot.shape[1] + text.shape[1]
    both = np.zeros((height, width, 4), np.uint8)
    for part, left in ((dot, 0), (text, dot.shape[1])):
        top = (height - part.shape[0]) // 2
        both[top : top + part.shape[0], left : left + part.shape[1]] = part
    return both


def _dot(state, scale):
    size = round(DOT * scale)
    big = size * LARGER
    picture = np.zeros((big, big, 4), np.uint8)
    c, unit = big // 2, big / DOT

    def shape(colour, grow):
        colour = (*colour, 255)
        if state is State.DRAG:
            r = int((4 + grow) * unit)
            cv2.rectangle(picture, (c - r, c - r), (c + r, c + r), colour, -1, cv2.LINE_AA)
        elif state is State.SCROLL:
            reach = int(4 * unit)
            cv2.line(picture, (c, c - reach), (c, c + reach), colour, int((5 + 2 * grow) * unit), cv2.LINE_AA)
        elif state is State.PAUSED:
            for x in (c - int(3.2 * unit), c + int(3.2 * unit)):
                cv2.line(picture, (x, c - int(3 * unit)), (x, c + int(3 * unit)), colour, int((3 + 2 * grow) * unit), cv2.LINE_AA)
        else:
            cv2.circle(picture, (c, c), int((4.5 + grow) * unit), colour, -1, cv2.LINE_AA)

    shape(DARK, 1.6)  # an edge, so it shows on any background
    shape({State.MOVE: TEAL, State.DRAG: ORANGE, State.SCROLL: BLUE, State.PAUSED: ORANGE}.get(state, WHITE), 0)
    if state is State.HOVER:  # an open ring while nothing is pinched
        cv2.circle(picture, (c, c), int(2.4 * unit), (*DARK, 255), -1, cv2.LINE_AA)
    return _shrink(picture, size, size)


def _message(text, scale):
    size = round(TEXT_SIZE * scale)
    font = _text_font()
    left, top, width, height = cv2.getTextSize((0, 0), text, (0, 0), font, size)
    pad = round(8 * scale)
    w, h = width + 2 * pad, round(size * 1.35) + pad
    shape = np.zeros((h * LARGER, w * LARGER, 4), np.uint8)
    r = h * LARGER // 2
    cv2.line(shape, (r, r), (w * LARGER - r, r), (*DARK, 235), h * LARGER - 2, cv2.LINE_AA)
    picture = _shrink(shape, w, h)
    letters = np.zeros((h, w, 3), np.uint8)
    cv2.putText(letters, text, (pad - left, (h - height) // 2 - top), WHITE, font, size)
    amount = letters[:, :, :1].astype(np.float32) / 255
    picture[:, :, :3] = (picture[:, :, :3] * (1 - amount) + 255 * amount).astype(np.uint8)
    return picture


def _text_font():
    global _font
    if _font is None:
        _font = cv2.FontFace(str(FONT_FILE)) if FONT_FILE.exists() else cv2.FontFace("sans")
    return _font


def _shrink(picture, width, height):
    """Shrink without dark fringes, by weighting each colour with how solid it is."""
    solid = picture[:, :, 3:].astype(np.float32) / 255
    weighted = np.concatenate([picture[:, :, :3] * solid, solid * 255], axis=2)
    small = cv2.resize(weighted, (width, height), interpolation=cv2.INTER_AREA)
    colour = small[:, :, :3] / np.maximum(small[:, :, 3:] / 255, 1e-3)
    return np.concatenate([np.clip(colour, 0, 255), small[:, :, 3:]], axis=2).astype(np.uint8)
