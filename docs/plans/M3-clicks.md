# M3 Clicks Implementation Plan

> Built in one session with superpowers:executing-plans. Tick each box when its check passes.

**Goal:** Click, double-click, right-click and drag by hand, without accidental clicks or stuck buttons.

**Architecture:** The state machine from M2 gains the tap states in [GESTURES.md](../GESTURES.md) and returns a list of button actions. The controller runs those actions in order, after finishing any pointer movement. Everything that presses a button goes through one place that also knows how to release it.

**Spec:** [GESTURES.md](../GESTURES.md), [DECISIONS.md](../DECISIONS.md) D1, D2, D12, D23, D24.

## Global constraints

- A left click presses when the tap is released, and lets go 250 ms later or when a second pinch decides what it was.
- A tap is at most 200 ms long and moves at most 0.08 hand sizes.
- Press to press in a double-click stays under the Windows limit, read with `GetDoubleClickTime()`.
- Losing the hand never counts as a tap. Buttons are released 150 ms after the hand is lost.
- No clicks in the first 300 ms after a hand appears, or while fingertips are outside the picture.
- Recordings hold landmark numbers only, never pictures.

## Review focus

1. The camera freezes during a drag, so no results arrive: the button must still be released. (Task 3)
2. Thumb touches index and middle together: one left click, and no right click after it. (Task 1)
3. Pointing with the thumb resting on the middle finger: no right click. (Task 1)
4. A tap right after a move: the click lands where the pointer stopped, not where it was still gliding. (Task 2)
5. Closing the window or an error in the middle of a drag: the button is released. (Tasks 2 and 3)

### Task 1: Tap states

**Produces:** `Action` (`LEFT_DOWN`, `LEFT_UP`, `RIGHT_CLICK`), states `TAP_PENDING`, `SECOND_PRESS`, `DRAG`, `RIGHT_PRESSED`, and `GestureMachine.take_actions() -> list[Action]`. `Features` gains `middle_pinch`, `middle_curled` and `fingers_in_view`.

- [x] Tests at 15 and 30 FPS for every line in the "Tests required at M3" list in `GESTURES.md`, plus review focus 2 and 3.

### Task 2: Real buttons

**Produces:** `Mouse.left_down()`, `.left_up()`, `.right_click()`, `.release_all()`, `double_click_ms()`. `DryMouse` records the same calls.

- [x] Tests: tap, double tap, right tap and drag give the exact order of mouse calls. The other hand can take over after a tap. Stopping or failing in a drag releases the button.

### Task 3: Watchdog, recorder and debug window

**Produces:** a watchdog in `Controller`, `Recorder`, `--record NAME`, keys `,` and `.` for tap time, and the last action shown in the window.

- [x] Tests: 500 ms without results releases the button. A recording can be read back and replayed.
- [x] Try real clicks on a test window, update the docs, merge into `main`.
