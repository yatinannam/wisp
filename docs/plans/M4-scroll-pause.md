# M4 Scroll and pause

> Scrolling was replaced on the same day. See decision D51.

**Goal:** Scroll with two fingers, pause and resume by hand, and use less power when no hand is visible.

**Spec:** [BRIEF.md](../BRIEF.md) section 5, [GESTURES.md](../GESTURES.md), decisions D48 to D50.

## Parts

- [x] `wisp/features.py`: three new measurements. `two_fingers` (index and middle straight, ring and little finger folded), `two_tips` (the point between those two fingertips) and `is_fist`.
- [x] `wisp/gestures.py`: state `SCROLL`, entered from `HOVER` only. A fist never becomes a tap or a drag.
- [x] `wisp/scroll.py`: `Scroller` turns the distance from the start point into wheel movement.
- [x] `wisp/pause.py`: `FistHold` notices a fist held still for `pause_ms` and then opened.
- [x] `wisp/control.py`: scrolling needs control like a pinch does. While paused, nothing reaches the mouse.
- [x] `wisp/input_win.py`: `Mouse.scroll(across, up)`, 120 units to a notch.
- [x] `wisp/pipeline.py`: 5 checks a second after 10 seconds without a hand, full speed as soon as one appears.

## Review focus

1. Pausing in the middle of a drag must release the button.
2. Making a fist must not click, and opening it must not either.
3. Holding the fist longer must not pause and resume again.
4. The other hand must not scroll while one hand drags.
5. A single frame with the wrong pose must not interrupt scrolling.
6. Losing the hand while scrolling must stop the scrolling.
