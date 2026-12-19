# Research

Status: preliminary. This is a quick check made on 2026-12-19 while reviewing the brief. The full M0 research has not been done, and there is no "Features to adopt" table yet.

## Packages

From the PyPI JSON API on 2026-12-19. Sizes are Windows x64 wheels, compressed.

| Package | Version | Size | Licence | Note |
|---|---|---|---|---|
| [mediapipe](https://pypi.org/project/mediapipe/) | 1.5.0 | 33.8 MB | Apache-2.0 | Released 2026-12-18. Requires `opencv-contrib-python`, `matplotlib` and `sounddevice`. |
| [opencv-contrib-python](https://pypi.org/project/opencv-contrib-python/) | 5.1.0.95 | 59.3 MB | Apache-2.0 | Provides `cv2` |
| [opencv-python](https://pypi.org/project/opencv-python/) | 5.1.0.95 | 48.0 MB | Apache-2.0 | Also provides `cv2`. Do not install both. |
| [numpy](https://pypi.org/project/numpy/) | 2.5.5 | 12.6 MB | BSD-3-Clause and others | Needs Python 3.12 or later. Python 3.11 gets an older version. |
| [PySide6-Essentials](https://pypi.org/project/PySide6-Essentials/) | 6.12.1 | 81.9 MB | LGPL-3.0 or GPL | |
| [pystray](https://pypi.org/project/pystray/) | 0.19.5 | under 0.1 MB | LGPL-3.0 | Last release 2023-09-17 |
| [pynput](https://pypi.org/project/pynput/) | 1.8.2 | 0.1 MB | LGPL-3.0 | |
| [keyboard](https://pypi.org/project/keyboard/) | 0.13.5 | 0.1 MB | MIT | Last release 2020-03-23 |

`mediapipe`, `opencv-contrib-python` and `numpy` add up to 105.7 MB before Python or `matplotlib`. Meeting the 120 MB target probably means leaving unused modules out of the bundle.

## Competing projects

From the GitHub and PyPI APIs on 2026-12-19. Only the README of `slastra/pointer` has been read so far. No source code has.

| Project | Licence | State | Can we reuse code? |
|---|---|---|---|
| [hamoco](https://github.com/jorisparet/hamoco) | GPL-3.0 | 35 stars, last PyPI release 2022 | No, ideas only |
| [gazecontrol](https://pypi.org/project/gazecontrol/) | MIT | 1.0.0, released 2026-05-27. Pins `mediapipe<0.11`. | Yes, with credit |
| [slastra/pointer](https://github.com/slastra/pointer) | None stated | Last push 2026-11-05. Linux Wayland only. | No, ideas only |
| [Project Gameface](https://github.com/google/project-gameface) | Apache-2.0 | 633 stars, archived, last push 2024-08-30 | Yes, with credit |
| [virtual-mouse-yax-hackberry](https://pypi.org/project/virtual-mouse-yax-hackberry/) | MIT | 0.1.0, released 2025-10-12 | Yes, with credit |
| [AirCursor](https://github.com/Pythonpreran/Aircursor) | MIT | Last push 2025-05-29 | Yes, with credit |
| [rachts/Air-Mouse](https://github.com/rachts/Air-Mouse) | MIT | Last push 2025-12-13 | Yes, with credit |

Others to look at, found by searching the `virtual-mouse` topic: `virresh/matvt` (GPL-3.0, 401 stars), `HxnDev/Virtual-Mouse-using-OpenCV` (MIT, 65), `priscilla1207/virtual-mouse` (MIT, 54), `haarisxk/Waypoint` (licence needs checking, 51).

## Ideas already worth noting

All from the [slastra/pointer README](https://github.com/slastra/pointer):

- Many webcams throttle to about 15 FPS indoors because of a dynamic exposure setting, which it turns off on Linux. Wisp needs the Windows equivalent.
- It captures at 1280x720 in MJPG and runs detection on a 640x360 copy.
- It requires a gesture to hold for 3 frames. Wisp should use time instead, because 3 frames is 100 ms at 30 FPS and 200 ms at 15 FPS.
- Its troubleshooting section covers a stuck mouse button, so that failure is real. Wisp treats it as an anti-goal.

## Target machine

Intel Core Ultra 5 225U, 12 cores and 14 threads. Cameras: `1080p FHD Camera` and a virtual `Camera Share`. One display, reported as 1536x864 to a program that is not DPI-aware, which suggests 1920x1080 at 125%.

## Open questions for M0

The seven questions in section 3.2 of the brief, plus:

1. Does `mediapipe` 1.5.0 still offer `HandLandmarker` in `LIVE_STREAM` mode as the brief assumes? Published examples mostly target 0.10.
2. Can `matplotlib`, `sounddevice` and parts of `opencv-contrib-python` be left out without breaking the hand tracker?
3. How can low-light frame rate drops be turned off from Windows?
4. What is the best way to list cameras by name, so the virtual one is not picked by mistake?
