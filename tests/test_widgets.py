import runpy
from itertools import product
from pathlib import Path

import cv2
import numpy as np
import pytest

from wisp import widgets as ui
from wisp.settings_window import FIRST_GESTURES, GESTURES, WITH_FINGER

DRAWINGS = [drawing for _, gestures in GESTURES for _, _, drawing, _ in gestures]
DRAWINGS += sorted({drawing for _, drawing in WITH_FINGER.values()} - set(DRAWINGS))
PAPER, SKIN, ACTIVE, INK = "#ffffff", "#bbbbbb", "#00ff00", "#000000"


def brightness(colour):
    parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one, other):
    low, high = sorted((brightness(one), brightness(other)))
    return (high + 0.05) / (low + 0.05)


# Text, and everything it is written on
READ = [
    *product((ui.INK,), (ui.BASE, ui.PAGE, ui.CARD, ui.CARD_HOVER, ui.CONTROL, ui.CONTROL_HOVER)),
    *product((ui.INK,), (*ui.TINTS.values(), *ui.ON_TINTS.values())),
    *product((ui.QUIET,), (ui.PAGE, ui.CARD, ui.CARD_HOVER, ui.CONTROL)),
    *product((ui.RED,), (ui.CARD, *ui.TINTS.values())),
    *product((ui.ON_TEAL,), (ui.TEAL, ui.TEAL_HOVER)),
    (ui.TEAL, ui.PAGE), (ui.TEAL_HOVER, ui.CONTROL), (ui.TEAL_HOVER, ui.CONTROL_HOVER),
]  # fmt: skip


@pytest.mark.parametrize("mode", [0, 1], ids=["light", "dark"])
def test_all_text_can_be_read(mode):
    hard = [(text[mode], paper[mode]) for text, paper in READ if contrast(text[mode], paper[mode]) < 4.5]
    assert hard == []


@pytest.mark.parametrize("mode", [0, 1], ids=["light", "dark"])
def test_wisps_sign_stands_out(mode):
    for mood, colour in {"on": ui.TEAL, "off": ui.QUIET, "paused": ui.ORANGE, "problem": ui.RED}.items():
        assert contrast(colour[mode], ui.TINTS[mood][mode]) >= 3


@pytest.mark.parametrize("drawing", DRAWINGS, ids=" ".join)
@pytest.mark.parametrize("scale", [1, 1.5, 2])
def test_the_hands_fit_their_pictures(drawing, scale):
    picture = ui.hand(*drawing, 108 * scale, 80 * scale, PAPER, SKIN, ACTIVE, INK)
    assert picture.shape == (80 * scale, 108 * scale, 3)
    for edge in (picture[0], picture[:, 0], picture[:, -1]):  # at the bottom, the arm goes on
        assert (edge == 255).all()
    assert (picture == (0, 255, 0)).all(axis=2).any()  # the fingers that matter
    assert (picture == (0, 0, 0)).all(axis=2).any()  # and what to do with them


def test_every_gesture_has_a_picture_of_its_own():
    assert len(set(DRAWINGS)) == len(DRAWINGS)
    pictures = [ui.hand(*d, 108, 80, PAPER, SKIN, ACTIVE, INK) for d in DRAWINGS]
    for i, one in enumerate(pictures):
        assert not any(np.array_equal(one, other) for other in pictures[:i])
    assert {drawing for _, drawing in FIRST_GESTURES} <= set(DRAWINGS)


def test_what_wisp_does_shows_without_colour():
    looks = ("off", "ready", "moving", "dragging", "scrolling", "paused", "problem")
    pictures = [ui.ring(look, 104, "#ffffff", "#000000") for look in looks]
    for i, one in enumerate(pictures):
        assert all(np.abs(one.astype(int) - other).mean() > 1 for other in pictures[:i])


@pytest.mark.parametrize(
    ("installed", "name", "bold", "symbols"),
    [
        ({"Segoe UI Variable Text", "Segoe UI Variable Text Semibold", "Segoe UI", "Segoe Fluent Icons"},
         "Segoe UI Variable Text", "Segoe UI Variable Text Semibold", ("Segoe Fluent Icons", 20)),
        ({"Segoe UI", "Segoe UI Semibold", "Segoe MDL2 Assets"}, "Segoe UI", "Segoe UI Semibold", ("Segoe MDL2 Assets", 20)),
        (set(), "Segoe UI", "Segoe UI", None),
    ],
)  # fmt: skip
def test_fonts_that_are_missing_are_replaced(monkeypatch, installed, name, bold, symbols):
    monkeypatch.setattr(ui, "_installed", lambda: installed)
    assert ui.font(14) == (name, 14) and ui.font(14, bold=True) == (bold, 14)
    assert ui.symbols(20) == symbols


def test_the_pictures_in_the_readme_are_up_to_date():
    root = Path(__file__).parent.parent
    module = runpy.run_path(str(root / "packaging" / "make_gesture_pictures.py"))
    readme = (root / "README.md").read_text("utf-8")
    for name, drawing in module["pictures"]():
        saved = cv2.imread(str(root / "docs" / "pictures" / f"{name}.png"))
        assert np.array_equal(saved, module["draw"](drawing)), name
        assert f"docs/pictures/{name}.png" in readme
