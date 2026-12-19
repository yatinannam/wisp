# M2 Cursor Implementation Plan

> Built in one session with superpowers:executing-plans. Tick each box when its check passes.

**Goal:** Pinch and move the hand to move the real mouse pointer, smoothly, with release to reposition.

**Architecture:** Each tracking result goes through four small steps: measure the hand, decide the state, turn hand movement into a pointer target, and move the pointer. The first three are plain calculations with no Windows calls, so tests drive them with made-up hands and times.

**Tech stack:** Python 3.11, NumPy, Win32 through `ctypes`. No new dependencies.

**Spec:** [GESTURES.md](../GESTURES.md), [DESIGN.md](../DESIGN.md), section 6 of [BRIEF.md](../BRIEF.md).

## Global constraints

- Distances are divided by hand scale (wrist to middle knuckle) and corrected for the shape of the frame.
- Pinch closes below 0.25 and opens above 0.35.
- The pointer is frozen unless a pinch is moving it.
- Movement starts from the current hand position, so the pointer never jumps.
- Losing the hand freezes the pointer at once. The hand has 150 ms to come back.
- A hand that enters pinched does nothing until it opens.
- All timing uses timestamps.
- No clicks in M2. Taps, drags and right clicks are M3.

## Review focus

1. A closed fist has a thumb-to-index distance of 0.20 on a public test photo, which is below the pinch limit: it must not move the pointer. (Task 1)
2. Windows' own pointer acceleration must not be added on top of Wisp's. (Task 3)
3. The person uses the real mouse while Wisp runs: the next pinch starts from where the pointer is now. (Task 3)
4. Pushing past a screen edge, then coming back: the pointer moves back at once. (Task 3)
5. An error while handling a result: tracking goes on, the pointer stops, and the window says so. (Task 4)

## Files

| File | Responsibility |
|---|---|
| `wisp/config.py` | `Settings`: every number used below, with defaults |
| `wisp/features.py` | Landmarks to pinch distance, hand scale and anchor point |
| `wisp/gestures.py` | The state machine. M3 extends it. |
| `wisp/filters.py` | One Euro filter |
| `wisp/cursor.py` | Hand movement to pointer target: smoothing, acceleration, screen edges, rewind |
| `wisp/input_win.py` | Windows calls: move the pointer, read it, list screens |
| `wisp/control.py` | Connects the steps. Also glides the pointer between camera frames. |

### Task 1: Features

**Produces:** `Features(pinch, scale, palm, knuckle, index_curled)` and `measure(hand: Hand, aspect: float) -> Features`. Points are in frame heights.

- [x] Tests: the same hand at twice the distance gives the same pinch value. A wide frame does not stretch distances. A fist is `index_curled`, and a pinch or pointing finger is not.

### Task 2: States

**Produces:** `State` (`NO_HAND`, `ARMING`, `HOVER`, `PRESSED`, `MOVE`, `LOST`) and `GestureMachine(settings)` with `.update(now, features | None, side: str | None) -> State`.

- [x] Tests: 300 ms of steady open hand before `HOVER`. Entering pinched stays in `ARMING`. `PRESSED` becomes `MOVE` after 0.08 of movement, or after 200 ms. A pinch held for 5 s, then moved, is only ever `MOVE`. Values between 0.25 and 0.35 never flicker. Back within 150 ms resumes `MOVE`, later does not. The wrong hand is ignored, and one wrong label in the middle of a move is not enough to drop it. A fist never presses. Same results at 15 and 30 FPS.

### Task 3: Pointer

**Produces:** `OneEuroFilter(min_cutoff, beta)`, `CursorMover(settings, screens)` with `.begin(now, anchor, at)`, `.move(now, anchor, scale) -> (x, y)`, `.end(now) -> (x, y)`, and `Mouse` with `.position()`, `.move_to(x, y)`, `screens()`.

- [x] Tests: a still, noisy hand moves the pointer less than 2 pixels. The same hand distance moves further when fast than when slow. Moving out and back at one speed returns to the start. Screen edges hold, including gaps between screens of different sizes. Reversing at an edge responds at once. Release undoes a small slip but leaves a fast flick alone. Every pixel on screens up to 7680 wide survives conversion to `SendInput` units.

### Task 4: Connect it

**Produces:** `Controller(settings, mouse)` with `.handle(result: TrackResult, aspect: float)`, `.state`, `.error`, `.apply(settings)`, `.stop()`, and the `--debug --control` command.

- [x] Tests: a scripted hand moves a fake mouse. Nothing moves before a pinch. A real mouse move between pinches is respected. An error stops control and is reported, and tracking continues. The glide ends exactly on the target.
- [x] Live keys in the debug window: speed, smoothing, glide on or off, palm or knuckle.
- [x] Check on the laptop, update the docs, merge into `main`.
