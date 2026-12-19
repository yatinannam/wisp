"""Every number that shapes how Wisp feels, in one place."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # Hand
    hand: str = "right"  # "right", "left" or "either"
    anchor: str = "palm"  # the point the pointer follows: "palm" or "knuckle"

    # Gestures. Distances are in hand sizes (wrist to middle knuckle).
    pinch_close: float = 0.25
    pinch_open: float = 0.35
    tap_max_ms: float = 200
    tap_move_max: float = 0.08
    arm_ms: float = 300
    lost_grace_ms: float = 150

    # Pointer speed. Moving the hand by its own size moves the pointer this many
    # screen heights, depending on how fast the hand moves.
    speed: float = 1.0  # multiplies both gains
    slow_gain: float = 0.25
    fast_gain: float = 1.5
    slow_below: float = 0.5  # hand sizes per second
    fast_above: float = 4.0

    # Steadiness
    min_cutoff: float = 1.0  # Hz. Lower is steadier, higher follows faster.
    beta: float = 10.0  # Higher follows fast movement more closely.
    still_radius: float = 0.0015  # screen heights the target can wobble unnoticed

    # Letting go
    rewind_ms: float = 90
    rewind_max: float = 0.04  # screen heights. A longer move was meant, so it stays.

    # Fill the gaps between camera frames with small steps
    glide: bool = True
    glide_ms: float = 24
