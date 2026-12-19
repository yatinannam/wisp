# Gesture specification

Status: approved 2026-12-19. Replaces the gesture table in section 6 of the brief. Numbers are starting values to tune at M3, and every one of them is a setting.

Distances are divided by hand scale (wrist to middle-finger knuckle), so they work near to or far from the camera.

## Gestures

| Gesture | Action |
|---|---|
| Thumb and index pinch, then move | Move the cursor, like a trackpad. Releasing freezes it so the hand can be repositioned. |
| Quick thumb and index tap | Left click |
| Two quick taps | Double-click |
| Tap, then pinch again and hold | Drag until release |
| Quick thumb and middle tap | Right click |
| Index and middle extended, others curled, move up or down | Scroll. Speed follows the distance from the start point. |
| Open palm held for 1 second | Pause or resume |
| No hand for a while | Idle at a lower frame rate |

Holding a first pinch still does nothing. It never clicks and never drags, however long it lasts.

## How tap, double-click and drag are told apart

The button goes down when the first tap is released, and comes up only once Wisp knows what the tap was.

| What the hand does | What Windows receives |
|---|---|
| Tap, then nothing for 250 ms | Down at release, up 250 ms later: one click |
| Tap, then a second quick tap | Down, then up, down, up at the second release: double-click |
| Tap, then pinch and hold or move | Down, cursor moves, up at release: one clean drag |

Why not send a complete click on the first tap? The second press would then arrive as the second half of a double-click. Dragging a file would open it, and dragging across text would select whole words. A complete click would also open a link before it could be dragged.

The cost is that a single click finishes up to 250 ms after the tap. Most buttons and links act when the button comes up, so this delay is noticeable and is the first thing to judge by feel at M3.

## Settings

| Setting | Start value | Meaning |
|---|---|---|
| `pinch_close` | 0.25 | Pinch starts below this |
| `pinch_open` | 0.35 | Pinch ends above this |
| `tap_max_ms` | 200 | Longest pinch that counts as a tap |
| `tap_move_max` | 0.08 | Most movement allowed in a tap |
| `second_pinch_ms` | 250 | Time allowed between first release and second pinch |
| `freeze_ms` | 80 | Cursor freeze around pinch open and close |
| `click_after_ms` | 300 | No clicks this soon after a hand appears |
| `arm_ms` | 100 | How long a new hand must be seen before it can act |
| `open_ms` | 60 | How long it must have been open by then |
| `pause_hold_ms` | 1000 | Open palm hold |
| `idle_after_s` | 10 | No-hand time before idling |
| `rewind_ms`, `rewind_max` | 90, 0.04 | On release, undo movement from the last 90 ms if it was under 4% of the screen height. A longer move was meant, so it stays. |
| `lost_grace_ms` | 150 | How long the hand can vanish before buttons are released |

`second_pinch_ms` is 250 and not the brief's 350 for a reason. Windows measures a double-click from press to press, with a default limit of 500 ms. The worst case here is `second_pinch_ms + tap_max_ms`. At 350 that is 550 ms, so slow double taps would fail. At 250 it is 450 ms. Wisp reads the real limit with `GetDoubleClickTime()` and caps the window to fit.

## States

| State | Cursor | Left button | Leaves when |
|---|---|---|---|
| `NO_HAND` | frozen | up | A hand appears: `ARMING` |
| `ARMING` | frozen | up | Seen for `arm_ms` and open for `open_ms`: `HOVER`. A pinch made in between counts as soon as it is ready. |
| `HOVER` | frozen | up | Pinch, scroll pose or open palm |
| `PRESSED` | frozen | up | Quick release: `TAP_PENDING`. Moved or held past `tap_max_ms`: `MOVE` |
| `MOVE` | follows hand | up | Release: `HOVER` |
| `TAP_PENDING` | frozen | down | Window ends: up, `HOVER`. Second pinch: `SECOND_PRESS` |
| `SECOND_PRESS` | frozen | down | Quick release: double-click, `HOVER`. Moved or held: `DRAG` |
| `DRAG` | follows hand | down | Release: up, `HOVER` |
| `RIGHT_PRESSED` | frozen | up | Quick release: right click, `HOVER`. Otherwise: `HOVER` with no action |
| `SCROLL` | frozen | up | Pose ends: `HOVER` |
| `LOST` | frozen | unchanged | Hand back within `lost_grace_ms`: the state before. Otherwise: up, `NO_HAND` |
| `PAUSED` | frozen | up | Open palm held again, or hotkey |

## Safety rules

1. Losing the hand freezes the cursor at once. If the hand is not back within `lost_grace_ms`, every button is released. Losing the hand never counts as a tap, even if it comes back unpinched.
2. A hand that enters already pinched does nothing until the pinch opens once.
3. Pause, hotkey, exit and errors all release every button first.
4. Any other gesture during `TAP_PENDING` finishes the pending click before it starts.
5. When movement starts, it starts from the current hand position, so the cursor never jumps to catch up.
6. Either hand can be used. The first to pinch controls the pointer until it lets go. If the other one pinches meanwhile, it must open before it can take over. One hand can be chosen with the `hand` setting.
7. A fist is not a pinch. A pinch cannot start while the index finger is curled, and the hand must open after a fist.
8. If the hand moves while it is lost, the pointer does not jump to follow.
9. A tap with the thumb, index or middle fingertip outside the picture is not a click.
10. If no results arrive for 500 ms, for example because the camera froze, a held button is released.
11. If the thumb touches the index and middle fingers together, it is a left pinch. The middle finger must open again before it can right-click, and it cannot right-click while curled.

## Pointer feel

These are in `wisp/config.py`. The main ones can be tuned live in the debug window, and all of them can be set in `%APPDATA%\Wisp\settings.toml`.

| Setting | Start value | Meaning |
|---|---|---|
| `speed` | 1.0 | Overall pointer speed |
| `slow_gain`, `fast_gain` | 0.3, 2.2 | Screen heights moved per hand size of movement, slow and fast |
| `slow_below`, `fast_above` | 0.5, 2.5 | Hand sizes per second that count as slow and fast |
| `min_cutoff`, `beta` | 1.0, 20 | One Euro filter: steadiness and response |
| `still_radius` | 0.0025 | Wobble smaller than this share of the screen height is hidden |
| `glide` | on | Small steps between camera frames |
| `anchor` | palm | Point the pointer follows |

## Tests required at M3

All of these are in `tests/test_taps.py`, `tests/test_clicks.py` and `tests/test_gestures.py`.

- Tap, double tap, tap and drag, right tap, each at 30 FPS and at 15 FPS.
- Pinch held still for 5 seconds, then moved: movement only.
- Hand lost in every state: no button left down, no click sent.
- Hand lost for 100 ms during a drag: the drag continues. Lost for 200 ms: it ends.
- Hand entering while pinched: no events.
- Pinch distance hovering around the thresholds: no flicker.
- Slowest allowed double tap stays inside the Windows limit.
- A pointing hand with the thumb resting on the middle finger: no right click. On a public test photo that distance is 0.21, under the pinch limit.
