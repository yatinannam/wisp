<!-- Original project brief, kept word for word. Where it conflicts with
     docs/DESIGN.md or docs/DECISIONS.md, those two win. -->

# Wisp — Hand-Gesture Cursor Control for Windows

> Name: **Wisp**.
> Hand this file to Claude Code as the project brief. Read it fully before writing any code.

## 1. Goal

A Windows desktop app that lets me control the mouse with one hand in front of my laptop webcam, so I can browse, scroll and click without touching the laptop. Core interaction: **pinch to move the cursor, quick pinch to click, double pinch to select / double-click.** It should feel smooth and predictable, not like a jittery demo.

## 2. Constraints (hard)

- **OS:** Windows 11. Laptop webcam (720p typical).
- **Hardware:** Intel Core Ultra 5 225U, 16 GB RAM, integrated graphics only. Must run well on **CPU alone**. Target: under 15% CPU while tracking, under 60 ms hand-to-cursor latency.
- **Free only:** no paid APIs, no paid libraries, no services that need a card. Everything runs locally and offline.
- **Privacy:** camera frames never leave the machine and are never saved to disk.
- **Licenses:** before reusing code from any project below, check its license. Do not copy GPL code into this repo unless we agree to make this repo GPL too. Prefer MIT / Apache-2.0 / BSD sources, and credit them in `CREDITS.md`.

## 3. Phase 0 — Research first (do this before coding)

Do a proper research pass and write the results to `docs/RESEARCH.md`. Use web search and read the actual source code of competitors, not just their READMEs. For each one record: stack, gesture set, smoothing method, how clicks are detected, how they avoid accidental clicks, packaging, license, known problems (check their GitHub issues), and **features worth stealing**.

### 3.1 Projects to study (minimum list; find more)

| Project | Where | Why look |
|---|---|---|
| hamoco | PyPI `hamoco` | Mature Python app: left/right click, drag and drop, scroll |
| gazecontrol | PyPI `gazecontrol` | Pinch tap vs hold, window drag/resize, TOML settings, `--doctor` self-check, env-var config, hysteresis thresholds |
| slastra/pointer | github.com/slastra/pointer | One Euro / Kalman filter switching, calibration, motion prediction during brief occlusion, live sensitivity hotkeys |
| Project Gameface (Google) | github.com/google/project-gameface | Same MediaPipe stack (face instead of hand). Study "gesture size" thresholds, binding config JSON, cursor smoothing, mouse acceleration, PyInstaller packaging |
| gest (Bartosz Marcinkowski) | GitHub | Built as accessibility partner for Talon voice control |
| virtual-mouse-yax-hackberry | PyPI | Thumb+middle right click, thumb+pinky double click, pinch-hold drag, virtual keyboard |
| AirCursor | github.com/Pythonpreran/Aircursor | Gesture status overlay on video feed |
| rachts/Air-Mouse | GitHub | Kalman smoothing, air drawing |
| GestureOS | itch.io | Packaged .exe (250 MB — note the size problem) |
| HandX | Microsoft Store | Commercial competitor; volume control gesture; check reviews for complaints |
| Cursorly | Microsoft Store | Check what a paid product offers and charges |
| Ultraleap / Leap Motion, Apple Vision Pro, Meta Quest hand tracking | docs / HIG | Industry-grade pinch interaction design: hover feedback, pinch-to-select, how they avoid accidental input |

Also search GitHub for topics `virtual-mouse`, `hand-gesture-recognition` + `mouse-control`, and sort by stars and recent activity. Read 2–3 academic papers on webcam virtual mice (e.g. "HandMouse", IJACSA 2024) for gesture ergonomics.

### 3.2 Research questions to answer

1. Best way to get stable cursor movement from MediaPipe landmarks: which landmark to track, One Euro vs Kalman vs both, sensible default parameters.
2. Most reliable click detection that does not move the cursor when you pinch.
3. How others separate "tap" from "hold" from "move" from "drag".
4. Smallest practical packaging for a MediaPipe + OpenCV app on Windows (PyInstaller one-dir vs one-file, Nuitka, excluding unused modules). Target under 120 MB.
5. Best Windows API for input injection (SendInput via ctypes vs pynput vs pyautogui) and latency of each.
6. Whether MediaPipe's Gesture Recognizer task (built-in gestures like open palm, victory) is worth using alongside the Hand Landmarker.
7. Top complaints users have about existing tools (GitHub issues, Store reviews, Reddit). Our design should fix those.

End `RESEARCH.md` with a **"Features to adopt"** table: feature, source project, effort (S/M/L), and whether it goes in v1 or later. Show me this table before starting Phase 2.

## 4. Tech stack (default; change only with a reason from research)

- Python 3.11+
- `mediapipe` Tasks API — `HandLandmarker` in `LIVE_STREAM` mode (not the legacy `mp.solutions.hands`)
- `opencv-python` for camera capture
- Input injection: Win32 `SendInput` via `ctypes` (fallback: `pynput`). Do **not** use pyautogui with default settings (its built-in pause adds lag).
- Smoothing: One Euro filter (own implementation, ~40 lines)
- Tray icon and menu: `pystray` + `Pillow`
- Global hotkey: `keyboard` or `pynput`
- Overlay (cursor-state indicator): small always-on-top, click-through, transparent window (tkinter or PySide6; pick the lighter one)
- Config: `settings.toml` via `tomllib` / `tomli-w`
- Packaging: PyInstaller (one-dir), plus optional Inno Setup installer
- Tests: `pytest`

## 5. Architecture

```
wisp/
  main.py              # entry: tray, hotkeys, start/stop pipeline
  camera.py            # threaded capture, latest-frame-only queue
  tracker.py           # MediaPipe HandLandmarker wrapper (async)
  features.py          # landmark -> pinch distances, hand scale, finger states
  gestures.py          # state machine: IDLE / HOVER / PINCH_MOVE / CLICK / DRAG / SCROLL / PAUSED
  filters.py           # OneEuroFilter, optional Kalman
  cursor.py            # relative mapping, acceleration curve, multi-monitor bounds
  input_win.py         # SendInput: move, down, up, click, double-click, scroll
  overlay.py           # on-screen state dot / ring near cursor
  calibrate.py         # guided calibration wizard
  config.py            # load/save settings.toml, defaults, validation
  doctor.py            # `wisp --doctor`: camera, model, FPS, CPU check
tests/
  test_gestures.py     # state machine driven by recorded landmark sequences
  test_filters.py
  fixtures/            # recorded landmark JSON sequences (no images)
docs/
  RESEARCH.md
  GESTURES.md
```

Pipeline: camera thread grabs frames, drops stale ones, sends to `detect_async`. Callback computes features, runs the gesture state machine, applies filter + mapping, calls `input_win`. Keep UI work off the tracking thread.

## 6. Gesture specification (v1)

All distances are normalised by hand scale (distance wrist to middle-finger MCP), so they work near or far from the camera. All thresholds use hysteresis (e.g. pinch closes below 0.25, opens above 0.35) and are configurable.

| Gesture | Action | Notes |
|---|---|---|
| Thumb + index pinch, held, hand moves | Move cursor | Relative mode, like a trackpad. Releasing the pinch freezes the cursor, so you can reposition your hand ("clutch"). |
| Quick thumb + index tap (under ~200 ms, moved under a small threshold) | Left click | Decide on **release**, not on press. |
| Two taps within ~350 ms | Double-click / select | Second tap must be near the first. |
| Pinch, hold still ~400 ms, then move | Drag (mouse down until release) | Show a distinct overlay state so I know drag is active. |
| Thumb + middle tap | Right click | |
| Index + middle extended, others curled, move up/down | Scroll | Speed proportional to offset from start point. Horizontal scroll optional. |
| Open palm held ~1 s | Pause / resume tracking | Overlay shows paused state. |
| No hand for N seconds | Auto-idle (lower FPS to save battery) | |

Key implementation rules:
- **Cursor anchor = index-finger MCP (knuckle) or palm centre, never a fingertip.** Fingertips shift when you pinch, which makes the cursor jump on every click.
- Freeze cursor movement for ~80 ms around pinch close/open to kill click jitter.
- Acceleration curve: slow hand movement = precise, fast movement = covers the screen.
- Use only the dominant hand (configurable left/right); ignore a second hand.
- Every gesture and threshold must be remappable in `settings.toml`.

## 7. Scope

### v1 (must have)
1. Phase 0 research doc and "features to adopt" table.
2. Tracking pipeline at 30 FPS on CPU with latest-frame-only capture.
3. All gestures in section 6.
4. One Euro smoothing with sane defaults and live tuning hotkeys.
5. Tray app: start/stop, pause, settings, quit. Global hotkey toggle (default `Ctrl+Alt+H`).
6. Overlay showing state: hover / pinching / dragging / scrolling / paused.
7. Calibration wizard: comfortable hand zone, pinch threshold for my hand, sensitivity.
8. `settings.toml` with all thresholds, bindings and filter parameters.
9. `--doctor` command for camera/model/FPS/CPU diagnostics.
10. Multi-monitor and DPI-scaling support.
11. Packaged Windows build (PyInstaller one-dir) and a README with install steps.
12. Unit tests for the gesture state machine using recorded landmark sequences.

### v1.1 (should have — confirm after research)
- Start with Windows (optional, off by default).
- Per-app profiles (e.g. different scroll speed in browser vs. VS Code).
- Media gestures: play/pause, volume up/down, next/previous track.
- Swipe left/right for browser back/forward or virtual desktop switch.
- Low-light warning and auto exposure hint.
- "Precision mode" gesture that slows cursor for small targets.
- Recording tool to capture landmark sequences for new tests.

### Later (nice to have)
- Tauri or Electron front-end with MediaPipe JS for a nicer settings UI.
- Window drag/resize gestures (see gazecontrol).
- Voice commands via a local model (e.g. Vosk/Whisper.cpp) for typing.
- Custom gesture trainer (record a pose, map it to a shortcut).
- On-screen keyboard.

### Out of scope
- macOS / Linux builds in v1 (keep `input_win.py` behind an interface so they can be added).
- Cloud features, accounts, telemetry.
- Eye tracking.

## 8. Known limits to handle and document

- **Admin windows:** Windows blocks input injection into elevated windows (UIPI) unless the app also runs as admin. Detect it and show a tray notice; don't silently fail.
- **Arm fatigue:** default zone should be low in the frame so the elbow can rest on the desk.
- **Lighting:** detect low confidence / low brightness and warn.
- **Camera in use:** handle the camera being taken by Zoom/Meet; retry gracefully.
- **Battery:** camera stays on while active; reduce FPS when no hand is seen.
- **Accidental input:** nothing should click while the hand is entering or leaving the frame.

## 9. Milestones

1. **M0 Research** — `docs/RESEARCH.md` + features table. Stop and show me.
2. **M1 Tracking spike** — camera + HandLandmarker + debug window with landmarks, FPS and CPU readout.
3. **M2 Cursor** — pinch-to-move with One Euro filter, relative mapping, acceleration.
4. **M3 Clicks** — tap, double-tap, right click, drag via state machine + tests.
5. **M4 Scroll + pause** — scroll mode, open-palm pause, idle FPS drop.
6. **M5 App shell** — tray, hotkey, overlay, settings.toml, doctor.
7. **M6 Calibration** — wizard and per-user thresholds.
8. **M7 Package** — PyInstaller build, size check, README, CREDITS.md.

After each milestone: run tests, report what works, what doesn't, and measured FPS / CPU / latency.

## 10. Acceptance criteria for v1

- I can open a browser, scroll a page, click a link and double-click a word to select it using only my hand, in normal room light, without accidental clicks in a 5-minute session.
- Cursor does not visibly shake when my hand is held still.
- Clicking does not move the cursor off the target.
- CPU under 15% while tracking on my laptop; app idles when no hand is visible.
- Hotkey reliably turns everything off.
- Fresh Windows machine can install and run the packaged build without installing Python.

## 11. Working rules for Claude Code

- Do the research phase properly and cite sources (links) in `RESEARCH.md`.
- Ask me before adding any dependency that is large (>20 MB) or has a non-permissive license.
- Keep commits small, one milestone per branch or PR.
- Never save camera frames to disk, even in debug mode (landmark JSON only).
- Where you're unsure about a design choice, write both options in `docs/DECISIONS.md` and pick one with a reason.
