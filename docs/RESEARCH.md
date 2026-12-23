# Research (M0)

Date: 2026-12-19. Status: complete and approved. The speed figures were corrected during M1, see [tracking speed](#hand-tracking).

## Summary

1. **A close competitor already exists.** [Mausely](https://github.com/mahdidigitalx-oss/mausely) is free, MIT licensed, written in C++, and covers most of the v1 list in a 12 MB download. Wisp needs a clear reason to exist beside it.
2. **That reason is the trackpad model.** Every hand-tracking project whose movement code was read here maps hand position to screen position, or moves the cursor whenever the hand is open. None uses pinch-to-move with release-to-reposition, which is what lets the arm stay low and still.
3. **MediaPipe is fast enough, once Windows stops slowing it down.** It takes about 9 ms per frame and 2.4% of total CPU. Left alone, Windows slows background programs, and the same work takes about 55 ms.
4. **The 120 MB target can be met as a download.** A trimmed build with MediaPipe and OpenCV is 91 MB zipped and 239 MB on disk. OpenCV is the largest part.
5. **Small targets are the main risk.** In the HandMouse paper's test with experienced users, hitting a 6 mm target took a median of about 4 seconds by hand, against about 1 second with a mouse. Web links are often smaller than that.

## Measurements on the target laptop

Intel Core Ultra 5 225U, Windows 11, Python 3.11, `mediapipe` 1.5.0. The input was a still test photo padded to size and shifted slightly between frames. No camera was used, so real camera delay is still unknown.

### Hand tracking

**Corrected at M1.** Windows slows down programs that are not in the foreground, and Wisp is always in the background. Same photo, 640x480, 30 FPS, two runs of each:

| Windows power setting | Scene | Median | 95th percentile | CPU |
|---|---|---|---|---|
| Default | hand | 52 to 62 ms | 74 to 80 ms | 7.6% to 7.9% |
| Default | no hand | 58 to 65 ms | 81 to 87 ms | 7.5% to 8.0% |
| **Slowdown blocked** | hand | 9 ms | 10 to 11 ms | 2.0% to 2.3% |
| **Slowdown blocked** | no hand | 9 to 10 ms | 11 to 12 ms | 2.5% to 2.8% |
| Slowdown blocked, higher priority | both | 9 to 10 ms | 11 to 12 ms | 2.3% to 2.6% |

With the slowdown blocked, 640x360, 640x480 and 1280x720 all take 9 to 10 ms. CPU is about 2% for the two smaller sizes and 4% for the largest.

The table below is the first M0 measurement, made before this was known. It is kept for the record, and its times are too high. The ONNX Runtime times further down were taken the same way, so the two libraries have not been compared fairly.

| Setup | Median | 95th percentile | CPU at 30 FPS, share of whole processor |
|---|---|---|---|
| MediaPipe, 640x360 | 10.0 ms | 30.0 ms | 3.6% |
| MediaPipe, 640x480 | 25.8 ms | 33.1 ms | 5.5% |
| MediaPipe, 1280x720 | 25.7 ms | 33.5 ms | 5.3% |
| MediaPipe, 640x480, `LIVE_STREAM` | 24.5 ms | 34.1 ms | not measured |
| MediaPipe, no hand in view | not measured | not measured | 6.1% to 6.4% |

The 640x360 result changed between runs, which was the first sign of the slowdown. CPU is process time divided by 14 threads, so Task Manager may show a different number.

Looking for a hand costs about the same as following one once the slowdown is blocked.

The same kind of models, converted to ONNX and run alone in ONNX Runtime 1.32:

| Model | 1 thread | 2 threads | 4 threads |
|---|---|---|---|
| Hand landmarks, runs every frame | 12.7 ms | 6.6 ms | 3.5 ms |
| Palm detection, runs when the hand is lost | 25.8 ms | 15.5 ms | 9.2 ms |

These are model times only. Cropping and decoding would add to them.

### Package size

PyInstaller 6.22.3, one-dir. The first five were built and started, and each loaded its models and produced output. The last two are the size left after removing the OpenCV folder, and were not run.

| Build | On disk | Zipped | Ran |
|---|---|---|---|
| MediaPipe and OpenCV, untrimmed | 332 MB | 133 MB | yes |
| Same, without `matplotlib`, `sounddevice` and Pillow | 296 MB | 114 MB | yes |
| **Same, also without the FFmpeg and `dxcompiler` DLLs** | **239 MB** | **91 MB** | yes |
| ONNX Runtime and headless OpenCV | 231 MB | 87 MB | yes |
| Same, without the FFmpeg DLL | 192 MB | 71 MB | yes |
| MediaPipe without OpenCV | 128 MB | 52 MB | no |
| ONNX Runtime without OpenCV | 106 MB | 41 MB | no |

`mediapipe` imports `matplotlib`, `sounddevice` and `cv2` when it loads, even though hand tracking does not use them. Replacing them with empty stand-in modules works: MediaPipe still found the hand without any of the three. [VYRA](https://github.com/MazenMohamed20/VYRA) reports that simply excluding `matplotlib` breaks its build, so the stand-ins are needed.

### Mouse input

Zero-distance moves, 200 to 300 calls each, except 20 for the last row.

| Method | Median | 95th percentile |
|---|---|---|
| `SendInput` through `ctypes` | 0.14 ms | 0.28 ms |
| `pynput` | 0.09 ms | 0.34 ms |
| `pyautogui`, pause set to 0 | 0.14 ms | 0.59 ms |
| `pyautogui`, default pause | 100.5 ms | 101.5 ms |

This laptop's double-click limit is 500 ms, and both clicks must fall within a 4 pixel area.

## Answers to the research questions

### 1. Stable cursor movement

**Track the palm centre, filter with One Euro.**

- Palm centre (average of landmarks 0, 5, 9, 13 and 17) is what hamoco uses. Mausely also drives the pointer from the palm. VYRA, `slastra/pointer` and AirCursor follow the index fingertip and need extra work to stop clicks drifting.
- Even the palm moves a little when the hand changes shape. [Berkeley 2021](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2021/EECS-2021-119.pdf) saw this and found relative control handles it better, because past movement can be cleared when a gesture starts.
- [Berkeley 2024](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2024/EECS-2024-179.pdf) compared smoothing methods. One Euro had 55 pixels of jitter and 0.108 s of lag. A 5-frame average had 95 pixels and 0.085 s. A 20-frame average had 78 pixels and 0.353 s.
- Kalman is harder to tune (Berkeley 2021). No evidence found here says it beats One Euro for this job.
- Tuning follows the [method from the filter's authors](https://cristal.univ-lille.fr/~casiez/1euro): start at `min_cutoff` 1.0 and `beta` 0, lower `min_cutoff` until a still hand is steady, then raise `beta` until fast moves stop lagging. Other projects' values cannot be copied because `beta` depends on the units.
- For acceleration, Berkeley 2021 moved the cursor by the square of hand movement. Slow moves became precise and the whole screen stayed reachable.

**The evidence on relative control is mixed.** Berkeley 2021 rejected absolute control because people overshot. Berkeley 2024 continued the same project and chose absolute control as the best. Neither tested a pinch to engage movement. M2 must check this by use, not assume it.

### 2. Clicks that do not move the cursor

Wisp's cursor is frozen unless a pinch is moving it, so closing the fingers for a tap cannot shift it. The weak point is the other end: opening the fingers at the end of a move.

Mausely solves the equivalent problem by placing the click where the cursor was 100 ms earlier. Wisp should use the same idea on release: when a move ends, put the cursor back where it was about 80 to 100 ms before the pinch opened.

### 3. Telling tap, hold, move and drag apart

| Project | Tap | Drag starts | Protection |
|---|---|---|---|
| gazecontrol | under 220 ms and 18 px | held 280 ms | 120 ms cooldown |
| VYRA | release before 350 ms | held 350 ms | 5-frame vote, cursor frozen during the pinch |
| Mausely | button goes down at once | moved 18 px | smoothed probabilities, 100 ms rewind |
| Project Gameface | fires at threshold | held 500 ms | one threshold, no gap between on and off |
| slastra/pointer | 3 equal frames | separate hold mode | 3-frame rule |

All of these use time held or distance moved to start a drag. In Wisp a held pinch already means "move", so neither would work. Tap-then-hold is how trackpads solve it, as [libinput documents](https://wayland.freedesktop.org/libinput/doc/latest/tapping.html).

### 4. Smallest practical packaging

Use PyInstaller one-dir, with stand-ins for `matplotlib` and `sounddevice`, and without the FFmpeg and `dxcompiler` DLLs. That gives a 91 MB download. Removing OpenCV would save about 40 MB more, but Wisp would then need its own camera code.

One-file was not built. It unpacks itself on every start, so one-dir is the better fit. Nuitka was not tried. Its PyPI page lists the AGPL-3.0 licence, so check its terms before considering it.

### 5. Windows input method

Use `SendInput` through `ctypes`. All the options are fast enough once the `pyautogui` pause is removed, so the reason is control and one less dependency, not speed.

[Microsoft's documentation](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput) says that when Windows blocks input to an administrator window, neither the return value nor the error code says so. Wisp has to check whether the window in front is elevated, and cannot rely on an error.

### 6. MediaPipe Gesture Recognizer

Not needed. Its [built-in gestures](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer) include open palm and victory, but not pinch, which is the one Wisp depends on. It adds a classifier on top of the same kind of hand landmarks. Open palm and two fingers are simple rules, and most of the projects studied detect them that way.

### 7. What users complain about

| Complaint | Source | Wisp's answer |
|---|---|---|
| Making the gesture moves the cursor | [Gameface 8](https://github.com/google/project-gameface/issues/8) | Cursor frozen unless pinched, plus rewind on release |
| Accidental double clicks near the threshold | [Gameface 39](https://github.com/google/project-gameface/issues/39) | Separate open and close thresholds |
| Arm gets tired | [hamoco 3](https://github.com/jorisparet/hamoco/issues/3), Berkeley 2024 | Relative movement with a low resting hand |
| Wrong camera used, no way to choose | [hamoco 2](https://github.com/jorisparet/hamoco/issues/2) | Camera list by name |
| Does not work in administrator windows | [Gameface 10](https://github.com/google/project-gameface/issues/10) | Detect and tell the user |
| Cannot save settings under Program Files | [Gameface 58](https://github.com/google/project-gameface/issues/58) | Settings and logs in `%APPDATA%` |
| Mouse control does not start in the packaged app | [Gameface 5](https://github.com/google/project-gameface/issues/5), [37](https://github.com/google/project-gameface/issues/37) | Test the packaged build on a clean machine |
| Mouse button stays down | slastra/pointer README | `release_all()` and a watchdog |

No useful Reddit threads or Store reviews turned up, so this list comes from GitHub and papers.

### Extra questions raised during the brief review

1. **Does `mediapipe` 1.5.0 still have `HandLandmarker` with `LIVE_STREAM`?** Yes, and it ran here. The old `mp.solutions` interface is gone.
2. **Can unused parts be left out?** Yes, with stand-in modules.
3. **How can low-light frame drops be turned off?** Windows has a camera property for it, [auto exposure priority](https://learn.microsoft.com/en-us/windows-hardware/drivers/stream/ksproperty-cameracontrol-auto-exposure-priority). Setting it to 0 keeps the frame rate constant, at the cost of a darker picture. Whether this laptop's camera obeys it needs testing at M1.
4. **How are cameras listed by name?** Through Media Foundation's `MFEnumDeviceSources`, as Mausely does.

## Projects studied

### Closest competitors

**[Mausely](https://github.com/mahdidigitalx-oss/mausely)**: MIT, C++20, version 0.1.0 (2026-09-26), 5 stars, 330 downloads.

- Stack: Media Foundation, ONNX Runtime, the MediaPipe models, `SendInput`, ImGui.
- Gestures: open hand moves, index pinch clicks and drags, middle pinch right-clicks, V sign scrolls, fist held for 0.8 s pauses.
- Smoothing: a small trained network, with One Euro as an option. Its claim to beat One Euro comes from synthetic data.
- Accident prevention: click rewind, must open a hand that enters pinched, buttons released when the hand is lost, starts paused.
- Reported speed: about 7.5 to 12 ms from frame to mouse event on a 2012 laptop.
- Gaps: no tray icon, no remapping, absolute movement only. No user issues filed yet.

**[VYRA](https://github.com/MazenMohamed20/VYRA)**: MIT, Python, version 1.1.0 (2026-12-13), no stars.

- Stack: MediaPipe, OpenCV, Qt, `pynput`. Ships as one 129 MB file.
- Gestures: index finger moves, pinch clicks, held pinch drags, thumb up also clicks, dwell click.
- Smoothing: One Euro, a 2.5 px dead zone, and a short prediction.
- Accident prevention: stall watchdog, panic hotkey on its own thread, `--dry-run`.
- Its README says it has never been tested with a real webcam or desktop, so its default values are untested.

**[gazecontrol](https://pypi.org/project/gazecontrol/)**: MIT, Python, version 1.0.0 (2026-05-27).

- Stack: MediaPipe below 0.11, OpenCV, PyQt6, ONNX Runtime.
- Pinch closes at 0.22 and opens at 0.32. Moves and resizes whole windows. A double pinch opens a launcher.
- Useful camera code: tries Media Foundation before DirectShow, because DirectShow often returned black frames, and reopens a lost camera.

### Others

| Project | Licence | Moves with | Smoothing | Notes |
|---|---|---|---|---|
| [hamoco](https://github.com/jorisparet/hamoco) | GPL-3.0, ideas only | Palm centre, open hand | One Euro, `min_cutoff` 0.1 | Closing the hand stops the cursor, the nearest thing to Wisp's clutch |
| [slastra/pointer](https://github.com/slastra/pointer) | None, ideas only | Index tip | One Euro | Linux only. Predicts position for up to 20 missing frames |
| [Project Gameface](https://github.com/google/project-gameface) | Apache-2.0 | Head | Weighted average of recent positions | Archived. 197 MB zip. Its issues point to two forks, FaceCommander and GrimAssist |
| [gest](https://github.com/bm371613/gest) | GPL-3.0, ideas only | Not used | None | Two-handed pinches for click and scroll, with Talon for the cursor |
| [virtual-mouse-yax-hackberry](https://github.com/KrishP08/virtual_mouse) | MIT | Index tip | Average plus dead zone | Its distance function ignores height, so vertical gaps count as pinches |
| [AirCursor](https://github.com/Pythonpreran/Aircursor) | MIT | Index tip, stops while pinched | None | One short script with fixed pixel thresholds |
| [rachts/Air-Mouse](https://github.com/rachts/Air-Mouse) | MIT | Hand position | Kalman, then a simple average | Pinch threshold ignores distance from the camera |
| [dikolev1/HandMouse](https://github.com/dikolev1/HandMouse) | None, ideas only | Index tip, faster when the hand is faster | Not checked | README only. Runs as administrator, has profiles and custom gestures |

[Waypoint](https://github.com/haarisxk/Waypoint) was on the list to check. It is a mouse driver that hides from anti-cheat software, not a hand tracker, so it is not relevant.

### Commercial and packaged products

| Product | What was found |
|---|---|
| [HandX](https://apps.microsoft.com/detail/9n3ndzlnrmkz) | Movement, clicks, scrolling and volume. Claims a range of 1 to 3.5 feet. The listing is about six years old. No reviews could be retrieved. |
| [Cursorly](https://cursorly.app) | The site now describes an AI helper that points at on-screen controls, not hand tracking, and says there is no pricing yet. The Store page returned an error. The brief's description appears to be out of date, or about another product of the same name. |
| [GestureOS](https://futurifind.itch.io/gestureos) | 250 MB, as the brief says. Uses `pyautogui`. |

### Industry guidance

- [Apple](https://developer.apple.com/design/human-interface-guidelines/gestures): prefer gestures that work from a distance for buttons, and avoid raised arms even for short periods. Repeating similar movements also causes strain.
- [Meta, best practices](https://developers.meta.com/horizon/design/hands-best-practices/): visual or sound feedback is critical because there is no button to feel. Let arms rest at the sides.
- [Meta, limitations](https://developers.meta.com/horizon/design/hands-limitations-mitigations/): decide what happens when tracking is lost in the middle of an action, and test for stuck grabs and repeated actions.

Ultraleap's documentation was not reviewed.

### Papers

- [HandMouse, IJACSA 2024](https://thesai.org/Downloads/Volume15No11/Paper_63-Replace_Your_Mouse_with_Your_Hand_HandMouse.pdf): 27 people. None preferred it to a mouse for work, and 22 preferred it in public places. Overall about 3.2 times slower than a mouse. Targets under 12 mm were unreliable.
- [Berkeley 2021](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2021/EECS-2021-119.pdf): compares absolute, relative and joystick control.
- [Berkeley 2024](https://www2.eecs.berkeley.edu/Pubs/TechRpts/2024/EECS-2024-179.pdf): compares smoothing methods, and names arm fatigue from laptop cameras as unsolved.

## Features to adopt

Effort: S is under half a day of work for one developer, M is one to two days, L is more.

| Feature | Source | Effort | When |
|---|---|---|---|
| Palm centre as the cursor anchor | hamoco, Mausely | S | v1 |
| Rewind the cursor when a move ends | Mausely, adapted | S | v1 |
| Acceleration curve, slow is precise | Berkeley 2021, dikolev1/HandMouse | S | v1 |
| A hand entering pinched must open first | Mausely | S | v1, already in the spec |
| Short grace period when the hand is lost, then release | VYRA | S | v1, changes the spec |
| Watchdog that releases buttons if tracking stalls | VYRA | S | v1 |
| Hotkey on its own thread, so it works if tracking hangs | VYRA | S | v1 |
| `--dry-run`, shows actions without moving the mouse | VYRA | S | v1 |
| Start paused | Mausely, dikolev1/HandMouse | S | v1, as a setting |
| Choose the camera by name | Mausely | M | v1 |
| Keep 30 FPS in low light, and warn if it drops | slastra/pointer | M | v1 |
| Media Foundation first, reopen a lost camera | gazecontrol | S | v1 |
| Search for a hand less often when idle | Mausely | S | v1 |
| Correct for frame shape before measuring distances | VYRA | S | v1 |
| Do not mistake a fist for a pinch | VYRA | S | v1 |
| Pinch thresholds set by calibration | gazecontrol and VYRA disagree on values | M | v1, already planned |
| Smooth scrolling in small steps, with sideways scroll | Mausely | S | v1 |
| Settings and logs in `%APPDATA%` | Gameface issue 58 | S | v1 |
| Stand-ins for unused MediaPipe imports | This research | S | v1 |
| Sound on click | Meta | S | v1.1 |
| Drag lock, to reposition the hand during a long drag | libinput | M | v1.1 |
| First-run practice screen | VYRA | M | v1.1 |
| Trained smoothing model | Mausely | M | v1.1, only if One Euro falls short |
| ONNX Runtime in place of MediaPipe | Mausely | L | v1.1, or sooner if latency misses the target |
| Dwell click | VYRA | S | Later |
| Record custom gestures | dikolev1/HandMouse, Mausely | L | Later |
| Move and resize windows | gazecontrol | M | Later |
| Control administrator windows with a signed build | FaceCommander | L | Later |

## Limits of this research

- No camera was opened during M0, and no competitor was run. Comments on how they behave come from their code and documentation.
- For the larger projects, only the gesture, smoothing, input, camera and packaging code was read.
- Clones were taken on 2026-12-19 from each project's main branch.

## Existing models and data for pinches

Date: 2026-12-19. Question: can something already trained tell an index finger pinch from a middle finger pinch, at any angle, on a laptop CPU?

| Candidate | What it offers | Licence | Verdict |
|---|---|---|---|
| [Mausely](https://github.com/mahdidigitalx-oss/mausely) gesture model | Move, index pinch, middle pinch, scroll and fist, from 81 hand measurements that ignore the angle | MIT | Best match, tested below |
| [HaGRID v2](https://github.com/hukenovs/hagrid) | About 1 million photos with hand points | A variant of CC BY-SA 4.0 | No middle finger pinch |
| [DeltaDorsal](https://github.com/hilab-open-source/deltadorsal) | Index, middle and ring finger pinches | CC BY 4.0 | Made for cameras worn on the head. The paper reports 87% for the middle finger. |
| [WiLoR](https://github.com/rolpotamias/WiLoR) | More detailed 3D hands | CC BY-NC-ND | Non-commercial, and needs far more computing power |
| MediaPipe Gesture Recognizer | Open palm, fist, victory and others | Apache-2.0 | No pinches |

Mausely's model on labelled parts of Yatin's first recording:

| Frames | Right |
|---|---|
| Index taps, fingers closed | 62% |
| Index taps, fingers open | 100% |
| Middle finger taps, fingers closed | 0%, all taken for an open hand |

It learned from computer-made hands whose pinches are under 0.15 hand sizes apart. Yatin's are often 0.15 to 0.25. The test was also not quite fair: the model expects MediaPipe's separate 3D points, which the recordings did not contain yet. They do now.

Its measurements are still useful. A model trained on them with wider computer-made pinches was right 99.7% of the time for side-on hands, against 96.9% for distance in the picture. Computer-made hands are easier than real ones, so only a real `--teach` session will show the true difference.

## Pointing with the index finger

Date: 2026-12-23. Question: which tools point from the index finger, and what makes that accurate? Statements come from code, from papers, or only from a product's own page, as noted.

| Tool | What it does | Licence |
|---|---|---|
| [NonMouse](https://github.com/takeyamayuki/NonMouse) | Draws a circle on the index fingertip. The most popular one found | Apache-2.0 |
| [AirPoint](https://github.com/Notmytypeo/AirPoint) | "Move right index finger: Move pointer". The most refined pointer code found | None, so nothing may be reused |
| [Cenno](https://cennoapp.com/) | Index finger points, pinch clicks (its own page) | Closed source |
| [HandGestureAutomation](https://github.com/uni-creator/HandGestureAutomation) and many copies | A dot on the fingertip | MIT |

| Finding | Source |
|---|---|
| Selecting from 4 m with a bare hand: 22.5% errors for a finger ray, 3.5% for relative movement | [Vogel and Balakrishnan 2005](https://www.dgp.toronto.edu/public_user/ravin/papers/uist2005_distantpointing.pdf) |
| Less gain when slow and catching up later: 5.4% errors against 14.8%, and 19% faster. Tested with a laser pointer | [Koenig et al. 2009](https://kops.uni-konstanz.de/server/api/core/bitstreams/8296f462-e601-479e-8563-7226e29ea971/content) |
| 72% of the errors with bare-hand pinches came from the pinch itself. Its direction differs between people, so a fixed correction does not work | [Wolf et al. 2020](https://www.uni-ulm.de/fileadmin/website_uni_ulm/iui.inst.100/institut/mitarbeiterbereiche/wolf/HeisenbergCHI20.pdf), [Qiu et al. 2026](https://arxiv.org/abs/2602.01061) |
| The direction of the finger is a poor guide: 24.6% errors, against 16.9% for the wrist | [Sultana et al. 2026](https://cs.uwaterloo.ca/~dvogel/gi2026/papers/1023a.pdf) |

What follows for Wisp: use the position of the finger and never its direction, keep a way to reposition, slow down for precision, and take the place of a click from before the pinch. See D74.
