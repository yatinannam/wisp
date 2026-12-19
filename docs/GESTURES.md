# Gesture specification

Status: in use since M3. Tuned on 2026-12-19 from a 224 second recording of Yatin's hand.

Distances are divided by hand size (wrist to middle-finger knuckle), so they work near to or far from the camera. Every number is a setting in `wisp/config.py`. The main ones can be tuned live in the debug window, and all of them can be set in `%APPDATA%\Wisp\settings.toml`.

## Gestures

| Gesture | Action |
|---|---|
| Thumb and index pinch, then move | Move the pointer, like a trackpad. Letting go freezes it so the hand can be repositioned. |
| Thumb and index tap | Click |
| Two taps | Double-click |
| Tap, then pinch again and move | Drag until release |
| Thumb and middle tap | Right-click |
| Index and middle extended, others curled, move up or down | Scroll, faster the further from the start point (M4) |
| Open palm held for 1 second | Pause or resume (M4) |
| No hand for 10 seconds | Idle at a lower frame rate (M4) |

Either hand works. The first to pinch has control until it lets go.

## How gestures are told apart

**Movement decides, not time.** A pinch that stays in place and ends within 0.8 seconds is a tap. A pinch that moves more than 0.07 hand sizes is a move. A still pinch that lasts longer than 0.8 seconds does nothing.

**Nothing is clicked until the gesture is clear.** After a tap, Wisp waits up to 0.22 seconds for a second pinch.

| What the hand does | What Windows receives |
|---|---|
| Tap, then nothing | One complete click, at the end of the wait |
| Tap, then a second tap | One complete double-click, at the second release |
| Tap, then pinch and move | The button goes down when the movement starts, and up at release |
| Tap, then pinch and hold still for 0.8 seconds | The button goes down and stays down until release |

Only a drag ever holds the button. Because a double-click is sent in one go, it works however slowly the two taps were made.

**Opening is judged by context.**

- Between quick taps the fingers barely open. After a tight pinch that has not moved, opening by 0.08 for two frames is enough.
- While moving or dragging, a loose pinch wobbles open for a frame or two. There, the fingers must stay apart by more than 0.35 for 60 ms. The pointer is held still during that time.

## Where the numbers come from

| Measured in the recording | Value |
|---|---|
| Length of a deliberate single tap | 0.46 to 0.66 s |
| Movement during a tap | under 0.06 hand sizes |
| Movement during a real move | nearly always over 0.10 |
| Finger gap while pinched tightly | 0.09 to 0.14 |
| Widest gap between the taps of a double tap | 0.29 to 0.42 |
| Index finger gap during a right-click tap | 0.29 to 0.58, with the middle finger at 0.16 to 0.21 |
| Time the hand briefly went missing | mostly 30 to 450 ms |

Replaying the labelled part of the recording:

| Gesture | Done | M3 rules | Now |
|---|---|---|---|
| Single taps | 10 | 0 | 10 |
| Double taps | 5 | 0 | 5 |
| Right-click taps | 4 visible | 0 | 4 |

M3 allowed only 0.2 seconds for a tap, so nearly every tap became a move. Of the five double taps, one became a single click and two became drags.

These results come from the same recording the numbers were tuned on, so a new recording is needed to confirm them.

## Gesture settings

| Setting | Value | Meaning |
|---|---|---|
| `pinch_close` | 0.25 | A pinch starts below this |
| `pinch_open` | 0.35 | A pinch ends if it stays above this |
| `pinch_wide` | 0.5 | A pinch that has not moved ends at once above this |
| `tap_release_ms`, `move_release_ms` | 30, 60 | How long "stays" is for a still pinch, and while moving |
| `tight_pinch`, `tap_rise` | 0.17, 0.08 | After a pinch tighter than the first, opening by the second is enough |
| `tap_min_ms`, `tap_max_ms` | 50, 800 | Shortest and longest tap |
| `tap_move_max` | 0.07 | Most movement allowed in a tap |
| `second_pinch_ms` | 220 | Time to pinch again after a tap |
| `right_margin` | 0.08 | How much closer the middle finger must be than the index finger |
| `settle_ms` | 150 | No taps this soon after a move |
| `click_after_ms` | 300 | No clicks this soon after a hand appears |
| `arm_ms`, `open_ms` | 100, 60 | How long a new hand must be seen, and be open |
| `lost_grace_ms` | 400 | How long the hand can vanish before everything is released |

## Pointer settings

| Setting | Value | Meaning |
|---|---|---|
| `speed` | 1.0 | Overall pointer speed |
| `slow_gain`, `fast_gain` | 0.3, 2.4 | Screen heights moved per hand size of movement, slow and fast |
| `slow_below`, `fast_above` | 0.5, 2.5 | Hand sizes per second that count as slow and fast |
| `speed_smoothing_ms` | 50 | Evens out acceleration |
| `min_cutoff`, `beta` | 1.0, 20 | One Euro filter: steadiness and response |
| `still_radius` | 0.0025 | Wobble smaller than this share of the screen height is hidden |
| `rewind_ms`, `rewind_max` | 90, 0.08 | On release, go back to where the pointer was when the fingers began to open, if it had settled there |
| `glide`, `glide_ms` | on, 24 | Small steps between camera frames |
| `anchor` | palm | Point the pointer follows |

## States

| State | Pointer | Button | Leaves when |
|---|---|---|---|
| `NO_HAND` | frozen | up | A hand appears: `ARMING` |
| `ARMING` | frozen | up | Seen and open for long enough: `HOVER`. A pinch made in between counts as soon as it is ready. |
| `HOVER` | frozen | up | Index pinch: `PRESSED`. Middle pinch: `RIGHT_PRESSED` |
| `PRESSED` | frozen | up | Moved: `MOVE`. Tap: `TAP_PENDING`. Other release: `HOVER` |
| `MOVE` | follows hand | up | Release: `HOVER` |
| `TAP_PENDING` | frozen | up | Wait ends: click, `HOVER`. Second pinch: `SECOND_PRESS` |
| `SECOND_PRESS` | frozen | up | Tap: double-click, `HOVER`. Moved, or held for `tap_max_ms`: `DRAG` |
| `DRAG` | follows hand | down | Release: `HOVER` |
| `RIGHT_PRESSED` | frozen | up | Tap: right-click, `HOVER`. Moved: `HOVER`. Index finger joins: `PRESSED` |
| `LOST` | frozen | unchanged | Hand back in time: the state before. Otherwise: `NO_HAND` |
| `SCROLL` (M4) | frozen | up | Pose ends: `HOVER` |
| `PAUSED` (M4) | frozen | up | Open palm held again, or hotkey |

## Safety rules

1. Losing the hand freezes the pointer at once. If it is not back within `lost_grace_ms`, the button is released. A pinch interrupted this way never counts as a tap.
2. A hand that enters already pinched does nothing until the pinch opens once.
3. Stopping, closing the window and errors all release the button first.
4. If no results arrive for 500 ms, for example because the camera froze, the button is released.
5. When movement starts, it starts from the current hand position, so the pointer never jumps to catch up. The same goes for a hand that moved while it was lost.
6. If the other hand pinches while one has control, it must open before it can take over.
7. A fist is not a pinch. A pinch cannot start while the index finger is curled, and the hand must open after a fist.
8. A tap with the thumb, index or middle fingertip outside the picture is not a click.
9. If the thumb touches the index and middle fingers together, it is a left pinch. The middle finger must open again before it can right-click, and it cannot right-click while curled.

## Tests

The rules are tested in `tests/test_taps.py`, `tests/test_gestures.py`, `tests/test_clicks.py` and `tests/test_cursor.py`, most of them at both 15 and 30 FPS. Several use finger gaps copied from the recording. The recording itself is not in the repo.
