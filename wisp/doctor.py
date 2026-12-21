"""`wisp --doctor`: checks everything Wisp needs, and says what to do about problems."""

import platform
import time
from dataclasses import dataclass

import json

from wisp import __version__, foreground, updates
from wisp.camera import CameraError, list_cameras
from wisp.config import load, settings_path
from wisp.engine import open_camera
from wisp.hand_model import load_model
from wisp.input_win import screens, use_real_pixels
from wisp.pipeline import Pipeline
from wisp.tray import parse_hotkey

GOOD, WARNING, BAD = "ok", "note", "PROBLEM"
WARM_UP_S, MEASURE_S = 3, 5
MOST_CPU, MOST_DELAY_MS, FEWEST_FPS, DARK = 15, 40, 25, 60


@dataclass(frozen=True)
class Check:
    name: str
    verdict: str
    text: str


def run():
    """Print the checks. Returns 1 if something needs fixing."""
    use_real_pixels()
    found = []
    for check in checks():
        print(f"[{check.verdict}] {check.name}: {check.text}", flush=True)
        found.append(check.verdict)
    print("Something needs fixing." if BAD in found else "Wisp can run on this computer.")
    return int(BAD in found)


def checks():
    settings, problems = load(settings_path())
    yield Check("Wisp", GOOD, __version__)
    yield Check("Windows", GOOD, platform.platform())
    sizes = ", ".join(f"{s.width}x{s.height}" for s in screens())
    yield Check("Screens", GOOD if sizes else BAD, sizes or "none found")
    yield Check("Settings", WARNING if problems else GOOD, " ".join(problems) or str(settings_path()))
    yield _hotkey(settings)
    yield _training()
    yield _rights()
    yield _updates(settings)
    yield from _camera(settings)


def _hotkey(settings):
    try:
        parse_hotkey(settings.hotkey)
    except ValueError as problem:
        return Check("Hotkey", BAD, str(problem))
    return Check("Hotkey", GOOD, settings.hotkey)


def _training():
    model, problem = load_model(settings_path().parent / "hand_model.npz")
    if problem:
        return Check("Finger training", WARNING, problem)
    return Check(
        "Finger training", GOOD if model else WARNING,
        "done" if model else "not done yet. It helps Wisp tell your fingers apart: wisp --teach",
    )  # fmt: skip


def _updates(settings, fetch=updates.fetch):
    if not settings.updates:
        return Check("Updates", GOOD, "turned off in Settings")
    try:
        found = updates.newest(json.loads(fetch(updates.API)), updates.version_of(__version__))
    except (OSError, ValueError) as problem:
        return Check("Updates", WARNING, f"GitHub could not be reached ({problem}). Wisp works without it.")
    if found is None:
        return Check("Updates", GOOD, "this is the newest version")
    return Check("Updates", WARNING, f"{'.'.join(map(str, found[0]))} is available. It installs when Wisp is not in use.")


def _rights():
    if foreground.is_administrator():
        return Check("Rights", WARNING, "Wisp runs as administrator. It does not need to.")
    return Check("Rights", GOOD, "normal. Windows blocks Wisp in programs that run as administrator.")


def _camera(settings):
    cameras = list_cameras()
    names = ", ".join(c.name + (" (virtual)" if c.is_virtual else "") for c in cameras)
    yield Check("Cameras", GOOD if cameras else BAD, names or "none found. Connect one, or check its privacy switch.")
    if not cameras:
        return
    try:
        pipeline = Pipeline(open_camera(settings), idle_after_s=WARM_UP_S + MEASURE_S + 5)
        pipeline.start()
    except (CameraError, OSError, RuntimeError) as problem:
        yield Check("Tracking", BAD, str(problem))
        return
    try:
        time.sleep(WARM_UP_S)
        pipeline.snapshot()
        time.sleep(MEASURE_S)
        snap = pipeline.snapshot()
    finally:
        pipeline.stop()
    yield from judge(snap)


def judge(snap):
    """Checks that need a running camera."""
    if snap.frame is None:
        yield Check("Tracking", BAD, "The camera opened but gave no picture. Close other programs that use it.")
        return
    height, width = snap.frame.image.shape[:2]
    slow = snap.camera_fps < FEWEST_FPS
    yield Check(
        "Camera speed", WARNING if slow else GOOD,
        f"{snap.camera_fps:.0f} pictures a second at {width}x{height}"
        + (". More light usually makes a webcam faster." if slow else ""),
    )  # fmt: skip
    light = snap.frame.image.mean()
    yield Check("Light", WARNING if light < DARK else GOOD, f"{light:.0f} of 255" + (". Turn on a light." if light < DARK else ""))
    if snap.delay_ms is None:
        yield Check("Tracking", BAD, "The hand tracker gave no results.")
        return
    late = snap.delay_ms > MOST_DELAY_MS
    yield Check("Tracking delay", WARNING if late else GOOD, f"{snap.delay_ms:.0f} ms" + (". Close demanding programs." if late else ""))
    busy = snap.cpu_percent > MOST_CPU
    yield Check("Processor use", WARNING if busy else GOOD, f"{snap.cpu_percent:.0f}%")
