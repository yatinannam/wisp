"""Project rules that are easy to break by accident."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).parent.parent
EMOJI = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\u2b00-\u2bff\ufe0f\u20e3]")
SAVES_PICTURES = re.compile(r"imwrite|imencode|VideoWriter\(|\.tofile\(|np\.save|\.tobytes\(")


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
        assert not SAVES_PICTURES.search(path.read_text("utf-8")), path.name


def test_no_pictures_or_videos_are_committed():
    media = {".jpg", ".jpeg", ".png", ".bmp", ".mp4", ".avi", ".mov", ".mkv"}
    assert [p.name for p in tracked_files() if p.suffix.lower() in media] == []
