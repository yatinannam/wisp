"""Every number that shapes how Wisp feels, and the file that stores changes to them."""

import math
import os
import tomllib
from dataclasses import dataclass, fields, replace
from pathlib import Path

CHOICES = {"hand": ("right", "left", "either"), "anchor": ("palm", "knuckle")}
# The first must be smaller than the second.
ORDERED = (("pinch_close", "pinch_open"), ("slow_below", "fast_above"))


@dataclass(frozen=True)
class Settings:
    # Hand
    hand: str = "either"  # "right", "left" or "either"
    anchor: str = "palm"  # the point the pointer follows: "palm" or "knuckle"

    # Gestures. Distances are in hand sizes (wrist to middle knuckle).
    pinch_close: float = 0.25
    pinch_open: float = 0.35
    tap_max_ms: float = 200
    tap_move_max: float = 0.08
    second_pinch_ms: float = 250  # after a tap, time to pinch again for a double-click or drag
    click_after_ms: float = 300  # no clicks this soon after a hand appears
    arm_ms: float = 100  # a new hand must be seen this long
    open_ms: float = 60  # and be open this long, so a hand sliding in cannot pinch
    lost_grace_ms: float = 150

    # Pointer speed. Moving the hand by its own size moves the pointer this many
    # screen heights, depending on how fast the hand moves.
    speed: float = 1.0  # multiplies both gains
    slow_gain: float = 0.3
    fast_gain: float = 2.2
    slow_below: float = 0.5  # hand sizes per second
    fast_above: float = 2.5

    # Steadiness
    min_cutoff: float = 1.0  # Hz. Lower is steadier, higher follows faster.
    beta: float = 20.0  # Higher follows fast movement more closely.
    still_radius: float = 0.0025  # screen heights the target can wobble unnoticed

    # Letting go
    rewind_ms: float = 90
    rewind_max: float = 0.04  # screen heights. A longer move was meant, so it stays.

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
    if isinstance(default, bool) or isinstance(value, bool):
        return isinstance(default, bool) and isinstance(value, bool)
    return isinstance(value, (int, float)) and math.isfinite(value) and value > 0


def _toml(value):
    if isinstance(value, bool):
        return str(value).lower()
    return f'"{value}"' if isinstance(value, str) else repr(value)
