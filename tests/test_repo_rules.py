"""Project rules that are easy to break by accident."""

import re
import runpy
import subprocess
import sys
import tomllib
from pathlib import Path

from wisp import __version__
from wisp.tray import QUIT_YOURSELF, WINDOW_CLASS

ROOT = Path(__file__).parent.parent
EMOJI = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\u2b00-\u2bff\ufe0f\u20e3]")
SAVES_PICTURES = re.compile(r"imwrite|imencode|VideoWriter\(|\.tofile\(|np\.save\(|\.tobytes\(")
# These store hand positions. test_teach.py and test_hand_model.py check that nothing else gets in.
MAY_SAVE_ARRAYS = {"hand_model.py", "teach.py"}
# Hands pictures to the window system in memory. In return, it may not touch files at all.
MAY_MAKE_BYTES = {"settings_window.py"}
TOUCHES_FILES = re.compile(r"\bopen\(|write_bytes|write_text|\.write\(|pathlib|shutil")


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
    return [ROOT / name for name in out.stdout.decode().split("\0") if name]


def test_no_emojis_in_the_repo():
    found = []
    for path in tracked_files():
        try:
            text = path.read_text("utf-8")
        except (UnicodeDecodeError, FileNotFoundError):
            continue
        found += [f"{path.name}:{n}" for n, line in enumerate(text.splitlines(), 1) if EMOJI.search(line)]
    assert found == []


def test_the_app_never_saves_camera_frames():
    for path in (ROOT / "wisp").rglob("*.py"):
        text = path.read_text("utf-8")
        if path.name in MAY_MAKE_BYTES:
            assert not TOUCHES_FILES.search(text), path.name
            text = text.replace(".tobytes(", "")
        assert not SAVES_PICTURES.search(text), path.name
        assert "np.savez" not in text or path.name in MAY_SAVE_ARRAYS, path.name


def test_no_pictures_or_videos_are_committed():
    media = {".jpg", ".jpeg", ".png", ".bmp", ".mp4", ".avi", ".mov", ".mkv"}
    # Except the drawings in the README. test_widgets.py checks that they are exactly what the code draws.
    script = runpy.run_path(str(ROOT / "packaging" / "make_gesture_pictures.py"))
    drawings = {ROOT / "docs" / "pictures" / f"{name}.png" for name, _ in script["pictures"]()}
    assert [p.name for p in tracked_files() if p.suffix.lower() in media and p not in drawings] == []


def test_no_module_hides_one_of_pythons_own():
    """In the packaged app, a file called wave.py would replace Python's wave module."""
    names = {p.stem for p in (ROOT / "wisp").glob("*.py")} - {"__init__", "__main__"}
    assert names & set(sys.stdlib_module_names) == set()


def test_the_version_is_the_same_everywhere():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    assert project["version"] == __version__


def test_the_installer_uses_the_right_messages():
    script = (ROOT / "packaging" / "installer.nsi").read_text("utf-8")
    assert '!define NAME "Wisp"' in script and '!define TRAY_WINDOW "${NAME}Tray"' in script
    assert WINDOW_CLASS == "WispTray"
    assert f"!define QUIT_YOURSELF {QUIT_YOURSELF:#06x}" in script
