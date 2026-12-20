"""Writes wisp/wisp.ico. Run it after changing icon() in wisp/pictures.py."""

import struct
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).parent.parent))

from wisp.pictures import ICON_FILE, icon


def ico_file(sizes=(16, 20, 24, 32, 48, 64, 256)):
    """The contents of a Windows icon file with all of these sizes."""
    pictures = [cv2.imencode(".png", icon(size, "on"))[1].tobytes() for size in sizes]
    start, directory = 6 + 16 * len(sizes), struct.pack("<HHH", 0, 1, len(sizes))
    for size, data in zip(sizes, pictures):
        directory += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), start)
        start += len(data)
    return directory + b"".join(pictures)


if __name__ == "__main__":
    ICON_FILE.write_bytes(ico_file())
