"""Every number that shapes how Wisp feels, and the file that stores changes to them."""

import json
import os
import tomllib
from dataclasses import dataclass, fields, replace
from pathlib import Path

CHOICES = {
    "hand": ("right", "left", "either"), "pointer": ("pinch", "finger"), "anchor": ("pinch", "palm"),
    "finger_point": ("knuckle", "tip"), "wave_left": ("next", "previous"),
}  # fmt: skip
# The first must be smaller than the second.
ORDERED = (("pinch_close", "pinch_open"), ("slow_below", "fast_above"), ("finger_slow_below", "finger_fast_above"))

LARGEST = 100  # for a number, or 100 times its default


@dataclass(frozen=True)
class Settings:
    # App
    camera: str = ""  # part of its name. Empty means the first real one.
    start_on: bool = True  # track as soon as Wisp starts
    show_dot: bool = True  # next to the pointer
    hotkey: str = "Ctrl+Alt+H"  # turns Wisp on and off
    set_up: bool = False  # the guided setup was done
    updates: bool = True  # look for new versions on GitHub

    # Hand
    hand: str = "either"  # "right", "left" or "either"
    pointer: str = "pinch"  # pinch and move it like on a trackpad, or point with the index "finger"
    anchor: str = "pinch"  # the point the pointer follows: "pinch" or "palm"

    # Gestures. Distances are in hand sizes (wrist to middle knuckle).
    pinch_close: float = 0.25  # never pinched above this
    pinch_open: float = 0.35  # always open above this
    pinch_open_min: float = 0.2  # never open below this
    pinch_wide: float = 0.5  # a pinch that has not moved opens at once above this
    tight_pinch: float = 0.17
    tap_rise: float = 0.08  # fingers open or close when the gap changes by this much
    move_rise: float = 0.12  # the same while moving or dragging, where it wobbles more
    tap_release_ms: float = 30  # how long the fingers must stay open
    move_release_ms: float = 60
    drag_release_ms: float = 100  # longer, because dropping something halfway is annoying
    tap_min_ms: float = 50
    tap_max_ms: float = 800
    double_click_ms: float = 800  # Windows' own limit while Wisp has control, usually 500
    tap_move_max: float = 0.075  # how far the pinch may travel in a tap, once it has settled
    tap_drift_max: float = 0.1  # the same, including the movement of closing the fingers
    regrip_ms: float = 200  # pinching again this soon after a move usually continues it
    regrip_move_max: float = 0.03  # so it needs less movement to start
    finger_away: float = 0.42  # the pinching finger itself is never this far from the thumb
    click_after_ms: float = 300  # no clicks this soon after a hand appears
    arm_ms: float = 100  # a new hand must be seen this long
    open_ms: float = 60  # and be open this long, so a hand sliding in cannot pinch
    lost_grace_ms: float = 400

    # Waving an open hand switches desktops, in the same direction as a touchpad swipe
    waves: bool = True
    wave_left: str = "next"  # or "previous"
    flick_distance: float = 1.0  # how far the fingertips swing, in hand sizes. Fitted by --teach-waves.
    wave_distance: float = 1.15  # how far the whole hand travels instead
    wave_ms: float = 350

    # A tap, then a pinch that moves, selects
    select_ms: float = 400  # how soon after the tap the pinch must close

    # Scrolling: thumb and middle finger grab the page. Hold them still first to drag instead.
    drag_hold_ms: float = 500
    scroll_speed: float = 1.0  # multiplies both of these
    scroll_slow: float = 4.4  # wheel notches for moving the hand by its own size, slowly
    scroll_fast: float = 13  # and quickly
    scroll_glide_ms: float = 350  # how long a thrown page keeps going
    scroll_natural: bool = True  # the page follows the hand, as on a phone

    # A fist held for a moment, then opened, pauses and resumes
    pause: bool = True
    pause_ms: float = 1000

    idle_after_s: float = 10  # without a hand, look for one less often

    # Pointer speed. Moving the hand by its own size moves the pointer this many
    # screen heights, depending on how fast the hand moves.
    speed: float = 1.0  # multiplies both gains
    slow_gain: float = 0.33
    fast_gain: float = 2.65
    slow_below: float = 0.5  # hand sizes per second
    fast_above: float = 2.5

    # The same when pointing with the index finger
    finger_speed: float = 1.0  # multiplies both gains
    finger_slow: float = 0.33
    finger_fast: float = 0.71  # 1.4 hand sizes for the height of the screen
    finger_slow_below: float = 0.5
    finger_fast_above: float = 1.5
    finger_point: str = "knuckle"  # follow its base, which a pinch hardly moves, or its "tip"
    finger_back_ms: float = 150  # a pinch acts where the pointer was before the fingers began to close
    finger_drag: float = 0.1  # hand sizes a pinch must move to drag

    # Steadiness
    min_cutoff: float = 0.5  # Hz. Lower is steadier, higher follows faster.
    beta: float = 40.0  # Higher follows fast movement more closely.
    speed_smoothing_ms: float = 50  # evens out acceleration
    still_radius: float = 0.0025  # screen heights the target can wobble unnoticed

    # Letting go
    rewind_ms: float = 90
    rewind_max: float = 0.08  # screen heights. A longer move was meant, so it stays.

    # Fill the gaps between camera frames with small steps
    glide: bool = True
    glide_ms: float = 24


def settings_path():
    return Path(os.environ.get("APPDATA", Path.home())) / "Wisp" / "settings.toml"


def load(path):
    """The saved settings and a list of problems. Bad values fall back to the default."""
    defaults = Settings()
    try:
        saved = tomllib.loads(path.read_text("utf-8"))
    except FileNotFoundError:
        return defaults, []
    except OSError as error:  # another program has it open
        return defaults, [f"The settings file could not be read ({error.strerror or error}). Using the defaults for now."]
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        backup = path.with_suffix(".broken.toml")
        path.replace(backup)
        return defaults, [f"The settings file could not be read ({error}). It was moved to {backup}."]

    good, problems = {}, []
    for name, value in saved.items():
        if not hasattr(defaults, name):
            problems.append(f'Unknown setting "{name}" was skipped.')
        elif _fits(name, value, getattr(defaults, name)):
            good[name] = value
        else:
            problems.append(f'Setting "{name}" cannot be {value!r}. Using {getattr(defaults, name)!r}.')
    settings = replace(defaults, **good)
    for low, high in ORDERED:
        if getattr(settings, low) >= getattr(settings, high):
            problems.append(f'"{low}" must be smaller than "{high}". Using the defaults for both.')
            settings = replace(settings, **{name: getattr(defaults, name) for name in (low, high)})
    return settings, problems


def save(settings, path):
    """Store only what differs from the defaults, so improved defaults still reach people."""
    lines = ["# Wisp settings. Delete a line to go back to its default."]
    for field in fields(settings):
        value = getattr(settings, field.name)
        if value != field.default:
            lines.append(f"{field.name} = {_toml(value)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_suffix(".tmp")
    unfinished.write_text("\n".join(lines) + "\n", "utf-8")
    unfinished.replace(path)  # all at once, so a crash cannot leave half a file


def _fits(name, value, default):
    if name in CHOICES:
        return value in CHOICES[name]
    if isinstance(default, str):
        return isinstance(value, str)
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(default, bool) and isinstance(value, bool)
    return isinstance(value, (int, float)) and 0 < value <= max(LARGEST, 100 * default)


def _toml(value):
    if isinstance(value, bool):
        return str(value).lower()
    return json.dumps(value, ensure_ascii=False) if isinstance(value, str) else repr(value)
