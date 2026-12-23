"""Writes the drawings of the gestures in the README. Run it after changing hand() in wisp/widgets.py."""

import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).parent.parent))

from wisp import widgets as ui
from wisp.settings_window import GESTURES, WITH_FINGER

FOLDER = Path(__file__).parent.parent / "docs" / "pictures"
SIZE = 216, 160  # twice as large as shown, for sharp screens
PAPER = "#ffffff"  # GitHub shows it on light and dark pages


def pictures():
    """(name, drawing) for every gesture."""
    drawings = [drawing for _, gestures in GESTURES for _, _, drawing, _ in gestures]
    drawings.append(WITH_FINGER["Move the pointer"][1])
    return [("-".join(drawing).replace(" ", "-"), drawing) for drawing in drawings]


def draw(drawing):
    return ui.hand(*drawing, *SIZE, PAPER, ui.SKIN[0], ui.TEAL[0], ui.INK[0])


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    for name, drawing in pictures():
        cv2.imwrite(str(FOLDER / f"{name}.png"), draw(drawing), [cv2.IMWRITE_PNG_COMPRESSION, 9])
