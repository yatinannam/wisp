# Gesture specification

Status: in use since M3. Tuned on 2026-12-19 from two recordings of Yatin's hand, 507 seconds in total.

Distances are divided by hand size (wrist to middle-finger knuckle), so they work near to or far from the camera. Every number is a setting in `wisp/config.py`. The main ones can be tuned live in the debug window, and all of them can be set in `%APPDATA%\Wisp\settings.toml`.

## Gestures

| Fingers | Tap | Pinch and move |
|---|---|---|
| Thumb and index | Click. Two taps make a double-click. | Move the pointer, like a trackpad. Letting go freezes it so the hand can be repositioned. |
| Thumb and index, just after a tap | Double-click | Select text, or drag, until release |
| Thumb and middle | Right-click | Scroll. The page follows the hand, and letting go while moving throws it. |
| Thumb and middle, held still for half a second | | Drag until release |

Holding thumb and middle finger still for 0.8 seconds also presses the button, for press-and-hold.

| Other gestures | Action |
|---|---|
| Wave an open hand left | Next desktop |
| Wave an open hand right | Previous desktop |
| Fist for 1 to 3 seconds, then open | Pause or resume |

The wave direction matches a touchpad swipe. Windows needs at least two desktops for this, which Task View (Windows key and Tab) can add.

After 10 seconds without a hand, Wisp looks for one 5 times a second and not 30. It is back at full speed as soon as one appears.

Either hand works. The first to pinch has control until it lets go. Two hands closer than half a hand size are one hand found twice, and the larger counts.

## How gestures are told apart

**The finger decides the kind, movement decides the rest.** A pinch that stays in place and ends within 0.8 seconds is a tap. A pinch that travels more than 0.075 hand sizes is a move or a drag. Nothing has to wait to see what comes next, so a click is sent the moment the fingers open.

**The pointer follows the pinch itself**, the middle of the outer joints of the thumb and the pinching finger. With the wrist resting on the desk, only the fingers move, and a point in the palm would hardly notice. Two details keep it steady:

- Closing the fingers moves that point a little, so travel is measured from 60 ms after closing.
- Opening them moves it a lot. As soon as they begin to open, Wisp follows the palm until the pinch ends, and only onwards. Hands often start back before the fingers are open.

**A wave is fast, sideways and open.** Either hand can wave either way, in one of two styles. At least three fingers must be straight, and the hand must move mostly sideways, all within 0.35 seconds.

- **Flick the wrist.** The fingertips swing at least 1 hand size while the palm moves much less, and the hand ends up leaning at least 16 degrees the way it waved.
- **Move the whole hand** at least 1.15 hand sizes.

What keeps other movements from counting:

- The other direction only counts 1.5 seconds after a wave, in either style, because bringing the hand back looks the same as a wave. A movement back that started too soon is used up. It does not count once the 1.5 seconds are over. This also holds when the hand left the picture in between.
- The same direction never counts twice within 0.4 seconds, so one long stroke is one wave.
- The same direction counts again once the hand has been upright, or has come back by 0.6 hand sizes. Several waves in a row move several desktops.
- A flick needs a hand that was already in view and open. Its fingertips may not have dropped by 0.9 hand sizes, because a hand going down to rest falls over sideways.
- A waving hand blurs, and the camera loses it for up to a third of a second. Wisp looks past that gap if the hand was already moving at 3.5 hand sizes per second. How far it jumped is measured with its usual size, because a blurred hand looks up to half as small. It ignores the left or right label, which often changes there.

`--teach-waves` asks for five waves with each hand in each direction, then picks the highest limits that still notice them.

**Selecting works like on a touchpad.** Tap, pinch again within 0.4 seconds, and move. In the seventh recording, Yatin did this ten times with gaps of 0.07 to 0.39 seconds. When only the pointer was meant to move, the gap was usually longer: never below 0.47 seconds in the fifth recording, but as short as 0.2 in the sixth.

Windows would take the tap and the new press for a double-click, and select whole words. It only does so within a few pixels, so Wisp presses 3 pixels higher. That stays on the same line of text, and selection goes letter by letter.

**Scrolling works like a phone screen.** The pinch grabs the page at the pointer.

- The page follows the hand: 4.4 wheel notches for moving it slowly by its own size, 13 for moving it quickly.
- Each stroke scrolls only up and down, or only sideways. It is sideways if the hand first goes at least twice as far across as up or down.
- Letting go at more than 4 notches a second throws the page. It slows down by about two thirds every 0.35 seconds. It is only thrown the way the whole stroke went, because hands often start back before the fingers open.
- The next pinch catches a gliding page. A tap with the middle finger then stops the page and does not right-click.
- If the pinch was still for half a second before it moved, it drags.

**A hand far from the camera is shakier.** In the recordings, a hand of 0.16 to 0.18 frame heights shook 2.6 times as much as one above 0.25, measured in hand sizes. Four things help:

- The camera runs at 1280x720.
- The pointer and the page follow the middle of six joints, three on the thumb and three on the finger, and not only the two fingertips.
- The smoothing allows for the size of the hand, so the pointer does not lag more when the hand is far away.
- `--teach` works best from the place where you normally sit.

**A fist pauses when it opens.** Pausing is for using your hands for something else in front of the camera, such as talking, eating or writing, without clicking by accident. It must have been held still for 1 to 3 seconds. Shorter ones happen in passing, and longer ones are a hand at rest: in 20 minutes of recordings the first kind lasted up to 0.8 seconds, and the only one of the second kind 4.3. While paused, Wisp still watches for a fist, but nothing reaches the mouse.

**Which finger it is gets judged over the whole pinch.** When the hand is side-on, the index and middle fingertips overlap in the picture, and single frames often show the wrong one closer. So:

- Every frame of the pinch votes, and the middle vote decides at the first movement or at release.
- Verdicts run from -1, surely the middle finger, to 1, surely the index finger. The index finger needs more than 0.3, so a near tie counts as the middle finger. A wrong left click does more harm than a wrong right-click.
- If the middle finger is the closer one, it is the middle finger, whatever the trained model says. The other way round proves nothing: from the side, the index finger often looks closer in a middle finger pinch.
- If the votes are unclear, Wisp looks at up to 6 frames before it starts moving, scrolling or dragging.
- Once one of these has started, the finger is settled. Turning the hand cannot switch between them.
- If the pinching finger is more than 0.42 from the thumb for 100 ms, the thumb has slid to the other finger. That starts a new pinch.

A vote comes from one of two places. Without training, it compares the two distances. After `--teach`, it comes from a small model that looks at the 3D shape of the whole hand and was trained on that person.

**Open and closed are relative.** People rest their fingers at very different distances, and while tapping quickly they barely open them. So Wisp compares each position with the ones just before it:

- Closing means the gap fell by 0.08 within 0.3 seconds, and is under 0.25.
- Opening means the gap rose by 0.08 above the tightest point of the pinch, for two frames.
- While moving, a loose pinch wobbles. There, the gap must rise by 0.12 above its usual value for 60 ms, or 100 ms during a drag.

This is what allows tapping on and on without ever opening the hand wide.

**A click has to be real.** The gap in the picture can bounce while the fingers close, and a finger can pass in front of the thumb without touching it. The tracker also guesses the hand in 3D, and there neither happens. So, for a pinch that has not moved:

- An opening that the 3D gap does not confirm, by rising 0.08, must last 100 ms instead of 30.
- The 3D gap must have fallen by at least 0.06, or it is not a click.
- The palm may move 0.2 hand sizes at most.
- If the index fingertip jumps onto the middle one from one frame to the next, the tracker has probably mixed them up. For 200 ms after that, an opening must last 100 ms.
- The longest tap, 0.8 seconds, is timed from when the fingers came close to their tightest, because they can rest nearly closed before it. The shortest, 50 ms, is timed until the release is certain.
- After a move, an index finger pinch is measured from where it settles, like any other. Before, a quick tap there counted as more moving.

**Every tap is exactly one click.** Windows turns two clicks into a double-click by itself if they are close enough in time. Its usual limit is 0.5 seconds, which some real double taps missed. While Wisp has control it raises the limit to 0.8 seconds, and then restores the person's own setting.

## Pointing with the index finger

Off by default. Turn it on in Settings, "Move the pointer with", or with `pointer = "finger"`. Not yet tried with a real hand (D74).

| Hand | What happens |
|---|---|
| Only the index finger straight | The pointer follows it. The little finger does not matter. |
| Any other pose | The pointer stays, so the hand can come back, like lifting a mouse |
| Thumb and index tap | Click, where the pointer was 150 ms before the fingers met |
| Thumb and index pinched and moved by 0.1 hand sizes | Drag, without a tap first |

The middle finger, waves and the fist work as always. The pointer stands still during them.

- The pose must be there, or gone, for 100 ms. The index fingertip must be 1.05 times as far from the wrist as its middle joint, and those of the middle and ring finger less than 1.0 times. A public photo of a pointing hand gives 1.33 and about 0.6. In 4113 frames of normal use, a stricter form of this test saw one pointing hand, so it should rarely start by accident.
- While the finger points, the same place of the finger is the same place on the screen. Moving it by 1.4 hand sizes crosses the height of the screen.
- Slow movement has less than half of that gain, for precision, and falls behind by up to 0.2 screen heights. Fast movement catches up, by at most 30% of its own size.
- Every start begins from where the pointer is, so it never jumps. Pushing past an edge of the screen moves the whole area along.
- The pointer follows the base of the index finger (the middle of landmarks 5 and 6), which a pinch hardly moves. `finger_point = "tip"` follows its upper joints (6, 7 and 8).
- A pinch takes the pointer back by at most 0.1 screen heights.
- The thumb may rest on the folded middle finger. While the hand points, its middle finger cannot pinch. In 13 recorded middle finger pinches the ring finger stayed straight, so those never looked like pointing at their start.
- After a pinch the pointer waits 150 ms, because opening the fingers moves the hand.
- If a real mouse moves the pointer, pointing goes on from there.

In the debug window with `--control`, `i` switches between the two ways, `u` between the two points, and `+` and `-` change the speed of the current one.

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

The second recording added this:

| Measured | Value |
|---|---|
| Finger gap between taps in a quick series | 0.28 to 0.35 |
| Time from one release to the next in a quick double tap | 0.16 to 0.34 s |

Replaying the labelled part of the first recording:

| Gesture | Done | M3 rules | Now |
|---|---|---|---|
| Single taps | 10 | 0 | 10 |
| Clicks from 5 double taps | 10 | 1 | 10 |
| Right-click taps | 4 visible | 0 | 4 |

In the second recording, which has no labels, the rules before this change found 28 taps and these find 44. Changing the main limits up or down by a tenth to a third gave nearly the same results, so they do not depend on exact values.

The numbers were tuned on these same recordings, and neither contains a middle finger drag.

## Gesture settings

| Setting | Value | Meaning |
|---|---|---|
| `pinch_close` | 0.25 | Never pinched above this |
| `pinch_open`, `pinch_open_min` | 0.35, 0.2 | Always open above the first, never below the second |
| `pinch_wide` | 0.5 | A pinch that has not moved ends at once above this |
| `tap_rise`, `move_rise` | 0.08, 0.12 | Change in the gap that counts as opening or closing, when still and while moving |
| `tight_pinch` | 0.17 | Below this, half of `tap_rise` is enough to close |
| `tap_release_ms`, `move_release_ms`, `drag_release_ms` | 30, 60, 100 | How long the fingers must stay open |
| `tap_min_ms`, `tap_max_ms` | 50, 800 | Shortest and longest tap |
| `tap_move_max`, `tap_drift_max` | 0.075, 0.1 | How far the pinch may travel in a tap, once settled and in total |
| `double_click_ms` | 800 | Windows' double-click limit while Wisp has control |
| `regrip_ms`, `regrip_move_max` | 200, 0.03 | Pinching again this soon after a move continues it after less movement |
| `finger_away` | 0.42 | The pinching finger itself is never this far from the thumb |
| `click_after_ms` | 300 | No clicks this soon after a hand appears |
| `arm_ms`, `open_ms` | 100, 60 | How long a new hand must be seen, and be open |
| `lost_grace_ms` | 400 | How long the hand can vanish before everything is released |

## Pointer settings

| Setting | Value | Meaning |
|---|---|---|
| `speed` | 1.0 | Overall pointer speed |
| `slow_gain`, `fast_gain` | 0.33, 2.65 | Screen heights moved per hand size of movement, slow and fast |
| `slow_below`, `fast_above` | 0.5, 2.5 | Hand sizes per second that count as slow and fast |
| `speed_smoothing_ms` | 50 | Evens out acceleration |
| `min_cutoff`, `beta` | 0.5, 40 | One Euro filter: steadiness and response |
| `still_radius` | 0.0025 | Wobble smaller than this share of the screen height is hidden |
| `rewind_ms`, `rewind_max` | 90, 0.08 | On release, go back to where the pointer was when the fingers began to open, if it had settled there |
| `glide`, `glide_ms` | on, 24 | Small steps between camera frames |
| `pointer` | pinch | "finger" points with the index finger |
| `finger_speed` | 1.0 | Its speed |
| `finger_slow`, `finger_fast` | 0.33, 0.71 | Screen heights per hand size when it points, slow and fast |
| `finger_slow_below`, `finger_fast_above` | 0.5, 1.5 | Hand sizes per second that count as slow and fast then |
| `finger_point` | knuckle | "tip" follows its upper joints |
| `finger_back_ms` | 150 | How far back in time a pinch looks for its place |
| `finger_drag` | 0.1 | Hand sizes a pinch must move to drag |
| `anchor` | pinch | Point the pointer follows, "pinch" or "palm" |
| `waves` | on | Waving switches desktops |
| `wave_left` | next | Set to "previous" to swap the directions |
| `flick_distance`, `wave_distance`, `wave_ms` | 1.0, 1.15, 350 | How far the fingertips swing, or the whole hand travels, and how fast |
| `tap_max_ms` | 800 | A pinch held longer does not click. Called "Time for a click" in the window |
| `select_ms` | 400 | How soon after a tap the next pinch must close to select. 1 turns it off. |
| `drag_hold_ms` | 500 | How long a middle finger pinch must be still before moving it drags. 1 makes it drag at once, without scrolling. |
| `scroll_speed` | 1.0 | Overall scrolling speed |
| `scroll_slow`, `scroll_fast` | 4.4, 13 | Wheel notches for moving the hand by its own size, slowly and quickly |
| `scroll_glide_ms` | 350 | How long a thrown page keeps going |
| `scroll_natural` | on | The page follows the hand. Turn it off to scroll the other way. |
| `pause`, `pause_ms` | on, 1000 | A fist pauses, and how long it must be held |
| `idle_after_s` | 10 | Seconds without a hand before Wisp rests |

## States

| State | Pointer | Button | Leaves when |
|---|---|---|---|
| `NO_HAND` | frozen | up | A hand appears: `ARMING` |
| `ARMING` | frozen | up | Seen and open for long enough: `HOVER`. A pinch made in between counts as soon as it is ready. |
| `HOVER` | frozen | up | Pinch with either finger: `PRESSED` |
| `PRESSED` | frozen | up | Moved with the index finger: `MOVE`, or `DRAG` just after a click. With the middle finger: `SCROLL`, or `DRAG` after `drag_hold_ms`. Tap: click or right-click, `HOVER`. Middle finger held for `tap_max_ms`: `DRAG`. Other release: `HOVER` |
| `MOVE` | follows hand | up | Release: `HOVER` |
| `DRAG` | follows hand | down | Release: `HOVER` |
| `LOST` | frozen | unchanged | Hand back in time: the state before. Otherwise: `NO_HAND` |
| `SCROLL` | frozen | up | Release: `HOVER` |
| `PAUSED` | frozen | up | Fist held and opened again, or the `p` key. Applies to both hands. |

## The dot by the pointer

White means that nothing is decided yet. Colour means that it is happening. The shape is that of what would come next.

| Dot | Meaning |
|---|---|
| White ring | Ready |
| Small white dot | Thumb and index pinched. Letting go clicks |
| White bar | Thumb and middle pinched. Letting go right-clicks, moving scrolls |
| White square | Moving now would select or drag |
| Teal dot | Moving the pointer, or a pinch held too long to click |
| Blue bar, orange square | Scrolling, dragging |
| Two orange bars | Paused |
| Teal or blue ring around a dot, for 0.15 seconds | Clicked, or right-clicked |

After a wave, a label says "Next desktop" or "Previous desktop" for as long as a wave back does not count.

## Safety rules

1. Losing the hand freezes the pointer at once. If it is not back within `lost_grace_ms`, the button is released. A pinch interrupted this way never counts as a tap.
2. A hand that enters already pinched does nothing until the pinch opens once.
3. Stopping, closing the window and errors all release the button first.
4. If no results arrive for 500 ms, for example because the camera froze, the button is released.
5. When movement starts, it starts from the current hand position, so the pointer never jumps to catch up. The same goes for a hand that moved while it was lost.
6. If the other hand pinches while one has control, it must open before it can take over.
7. A fist is not a pinch. A pinch cannot start while the index finger is curled, and the hand must open after a fist. A pinch that closes into a fist is dropped.
8. A tap with the thumb, index or middle fingertip outside the picture is not a click.
9. If the thumb touches the index and middle fingers together, it is an index pinch. The middle finger does not count while curled.
10. Wisp puts Windows' double-click limit back when it stops. Windows forgets the change at sign-out, so not even a crash makes it permanent.
11. With only one hand allowed, the other is dropped after 250 ms, even if it was there first or took the place of the allowed one. A shorter mix-up of left and right is ignored.
12. Turning off the fist in the settings ends a pause.
13. Pausing releases the button first. A pinch held while resuming must open before it counts.

## Tests

The rules are tested in `tests/test_scroll.py`, `tests/test_pause.py`, `tests/test_taps.py`, `tests/test_gestures.py`, `tests/test_clicks.py` and `tests/test_cursor.py`, most of them at both 15 and 30 FPS. Several use finger gaps copied from the recording. The recording itself is not in the repo.
