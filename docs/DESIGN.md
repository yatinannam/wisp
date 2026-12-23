# Wisp v1 design

Status: approved 2026-12-19. Updated with M0 and M1 measurements.

This document says what v1 is and why. The original request is in [BRIEF.md](BRIEF.md). Exact gesture behaviour is in [GESTURES.md](GESTURES.md). Reasons for individual choices are in [DECISIONS.md](DECISIONS.md).

## Intent

One hand in front of the laptop webcam replaces the mouse for everyday browsing: move, click, double-click, right-click, drag and scroll. It has to feel smooth and predictable. Accuracy and the absence of accidental input matter more than the number of gestures.

## Goals

- Browse, scroll, click a link and double-click a word by hand for 5 minutes in normal room light with no accidental clicks.
- The cursor does not visibly shake when the hand is still, and a click does not move it off the target.
- Under 15% CPU while tracking, measured as total CPU in Task Manager on the target laptop.
- Under 60 ms from hand movement to cursor movement while the camera delivers 30 FPS.
- Anything on the screen can be controlled by hand, including Wisp's own window. Windows run as administrator are the known exception, see the brief's section 8.
- The global hotkey always turns everything off and releases any held button.
- The packaged build runs on a clean Windows 11 machine without Python.

## Non-goals for v1

- macOS or Linux, cloud features, accounts, telemetry, eye tracking.
- Everything the brief lists under v1.1 and Later.

## Anti-goals

Any of these makes v1 a failure even if the feature list is complete:

- A mouse button stays stuck down.
- Something is clicked while the hand enters or leaves the frame.
- Pausing to aim at a small target triggers an action.
- A camera frame is written to disk or leaves the machine.

## Constraints

- Windows 11, Intel Core Ultra 5 225U (12 cores, 14 threads), 16 GB RAM, CPU only.
- Free. Works offline: the internet is only used to look for updates, which can be turned off. Permissive licences preferred. No GPL code in this repo.
- Ask before adding any dependency over 20 MB or with a non-permissive licence.
- No emojis anywhere: code, interface, docs, commits or pull requests.

## Approaches considered

| Approach | Strength | Weakness |
|---|---|---|
| **A. Python, MediaPipe Tasks, Win32 through ctypes (chosen)** | Fastest route to a working tracker. Matches the brief. Most prior art uses it. | The 120 MB package target is tight. |
| B. C# or C++ with ONNX Runtime | Smallest and fastest result. | The palm detection, cropping and landmark steps that MediaPipe provides would have to be rebuilt. |
| C. Tauri or Electron with MediaPipe JS | Nicest settings screens. | Runs a browser engine beside the tracker, and still needs native code for input. |

The brief set A as the default, and nothing found so far is a reason to change it. If the size target cannot be met at M7, B is the fallback to look at first.

## Architecture

The module layout is the one in section 5 of the brief. The flow is:

```
camera thread -> newest frame only -> HandLandmarker (async)
              -> features -> gesture state machine -> filter and mapping
              -> input_win (SendInput)
                         \-> overlay and tray (separate thread)
```

Rules that keep it testable and safe:

- `gestures.py` is pure. It takes a timestamp and hand features and returns events. It never touches the camera, the clock or Windows, so recorded landmark sequences can drive it in tests.
- All timing uses timestamps, never frame counts, because the frame rate changes with the light.
- `input_win.py` is the only module that injects input. It sits behind a small interface so another OS can be added later.
- `input_win.py` tracks which buttons it has pressed. Losing the hand, pausing, the hotkey, a crash handler and exit all call the same `release_all()`.
- The overlay and tray never run on the tracking thread.

## Latency budget

Measured on the target laptop. The delay inside the camera itself, before Windows hands over a frame, is still unknown.

| Step | 30 FPS | 15 FPS |
|---|---|---|
| Wait for next camera frame, worst case | 33 ms | 67 ms |
| Hand tracking, median, two processor threads | 13 ms | 13 ms |
| Mouse injection | under 1 ms | under 1 ms |
| Total before camera delay, worst case | about 47 ms | about 81 ms |

Steadying adds about 12 ms in recorded moves (25 ms before D73), and gliding up to 16 ms. A move therefore takes about 57 ms on average, before the camera's own delay. The 13 ms were measured on a photo of a hand, and still have to be measured on a real one. `beta`, `min_cutoff` and `glide` trade one for the other.

Windows can also hand over pictures late and in clumps, which adds up to about 30 ms on some frames. D33 evens out the movement, but cannot make a late picture arrive sooner.

At 30 FPS the tracking steps alone leave about 13 ms for the camera's own delay. The 13 ms depend on D13 in [DECISIONS.md](DECISIONS.md): without it, tracking alone takes 55 ms or more.

At 15 FPS the target is missed before any processing starts. Many webcams drop to about that rate indoors (see [RESEARCH.md](RESEARCH.md)), so Wisp must ask the camera for a fixed 30 FPS, measure what it actually gets, and warn when it falls short.

## Findings that shape the build

- The laptop has a real webcam (`1080p FHD Camera`) and a virtual one (`Camera Share`). Wisp must let the user pick a camera and must not assume index 0.
- Display scaling is on. Wisp must declare per-monitor DPI awareness or its coordinates will be wrong.
- `mediapipe` already installs `opencv-contrib-python`. Wisp must not also install `opencv-python`, because both provide the `cv2` module.
- The project folder is synced by OneDrive. The virtual environment and build output live outside it (see [TOOLING.md](TOOLING.md)).

## Milestones

Unchanged from section 9 of the brief: M0 research, M1 tracking, M2 cursor, M3 clicks, M4 scroll and pause, M5 app shell, M6 calibration, M7 package. M0 ends with the "Features to adopt" table and stops for review.

After M6 comes a round of tuning and debugging for all controls together. M7 ends with a public release on GitHub, see D59.

One addition: M1 also runs an early PyInstaller size check, so a packaging problem shows up early and not at M7.

## Left to the builder

- Cursor anchor: decided. The pointer follows the pinch itself, and the palm while the fingers open. The `k` key compares it with the palm alone. Pointing with the index finger is a setting (D74).
- Filter parameters and the acceleration curve: first values are set, to be tuned by feel.
- Python 3.11 or 3.12, whichever gives the smaller working bundle.
- Overlay drawing details, within the rule that it stays click-through and out of the tracking thread.
