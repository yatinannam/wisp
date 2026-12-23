<div align="center">

# Wisp

**Hand-gesture mouse control for Windows, through any webcam.**<br>
Pinch to move the pointer, tap to click, grab the page to scroll. Everything runs on your own computer.

[![Latest release](https://img.shields.io/github/v/release/yatinannam/wisp?style=flat-square&label=release&color=0b7f74)](https://github.com/yatinannam/wisp/releases/latest) ![Windows 11](https://img.shields.io/badge/Windows-11-0b7f74?style=flat-square) ![Python 3.11](https://img.shields.io/badge/Python-3.11-0b7f74?style=flat-square) [![MIT licence](https://img.shields.io/github/license/yatinannam/wisp?style=flat-square&color=0b7f74)](LICENSE)

[**Download**](https://github.com/yatinannam/wisp/releases/latest) · [Gestures](#gestures) · [How it works](#how-it-works) · [Configuration](#configuration) · [Troubleshooting](#troubleshooting) · [Development](#development)

</div>

https://github.com/user-attachments/assets/28c10767-f332-47d4-9a42-b24ca52c2606

> [!NOTE]
> Wisp is in beta. All gestures work, and the controls are still being tuned. Feedback is welcome in the [issues](https://github.com/yatinannam/wisp/issues).

## Features

- **The whole mouse by hand:** move, click, double-click, right-click, select text, drag, scroll and throw pages.
- **Either hand.** Optionally only the left or only the right one.
- **Switch virtual desktops** with a flick of the wrist, in the same direction as a touchpad swipe.
- **Pause** with a fist, so you can talk with your hands without clicking anything.
- **Learns your hand.** A one-minute setup fits Wisp to where you sit and how you pinch. A 90-second lesson teaches it to tell your index and middle finger apart.
- **Stays out of the way:** a tray icon, a global hotkey, and a small dot by the pointer that shows what Wisp sees.
- **Private.** Camera pictures never leave memory. No accounts and no telemetry since 0.3.0, see [Privacy](#privacy).
- **Light.** About 6% of a laptop processor while tracking, and 1% when no hand is in view.
- **Updates itself** from this repository's releases.

## Install

Requirements: Windows 11 (x64) and a webcam. No administrator rights.

1. Download `wisp-setup-<version>.exe` from the [latest release](https://github.com/yatinannam/wisp/releases/latest) and run it. It installs into `%LOCALAPPDATA%\Programs\Wisp` and adds a Start menu entry.
2. The installer is not code-signed, so SmartScreen may show *Windows protected your PC*. Choose **More info**, then **Run anyway**. You can first compare the file with the SHA-256 in the release notes: `Get-FileHash wisp-setup-<version>.exe`. PCs with Smart App Control turned on block unsigned installers completely.
3. Start Wisp, then run **Set up Wisp for you** and **Teach Wisp your fingers** from Home, sitting where you normally sit.

Version 0.1.0 cannot update itself. Install a newer version once by hand, and Wisp keeps itself up to date from then on. Uninstall Wisp in Windows Settings, under Apps.

## Gestures

| | Fingers | Gesture | Action |
|---|---|---|---|
| <img src="docs/pictures/index-move.png" width="108" alt="Thumb and index finger pinched, moving"> | Thumb and index | Pinch and move | Move the pointer. Release to reposition your hand, like lifting a mouse |
| <img src="docs/pictures/index-tap.png" width="108" alt="Thumb and index finger tapping"> | Thumb and index | Tap | Click. Two taps double-click |
| <img src="docs/pictures/index-tap-and-move.png" width="108" alt="Thumb and index finger tapping, then moving"> | Thumb and index | Tap, then pinch again and move | Select text, or drag |
| <img src="docs/pictures/middle-scroll.png" width="108" alt="Thumb and middle finger pinched, moving up and down"> | Thumb and middle | Pinch and move | Scroll. Release while moving to throw the page |
| <img src="docs/pictures/middle-tap.png" width="108" alt="Thumb and middle finger tapping"> | Thumb and middle | Tap | Right-click |
| <img src="docs/pictures/middle-hold-and-move.png" width="108" alt="Thumb and middle finger held, then moving"> | Thumb and middle | Pinch, hold still for 0.5 s, then move | Drag |
| <img src="docs/pictures/open-wave.png" width="108" alt="An open hand waving"> | Open hand | Flick the wrist left or right | Next or previous virtual desktop |
| <img src="docs/pictures/fist-hold.png" width="108" alt="A fist"> | Fist | Hold for 1 to 3 s, then open | Pause or resume |

**Ctrl+Alt+H** turns Wisp and the camera on and off from anywhere. The dot next to the pointer changes shape with your hand. White shows what letting go or moving would do, colour shows what is happening. The Gestures page in the app lists every shape.

<img src="docs/pictures/point-move.png" width="108" alt="A hand pointing with the index finger">

You can also **point with your index finger**: choose "Your finger" under Settings, "Move the pointer with". The pointer then follows the finger, a pinch clicks, and a pinch that moves drags. This is new and still being tuned.

The [gesture specification](docs/GESTURES.md) has every threshold and the recordings behind them.

## How it works

```
webcam (1280x720, 30 FPS, newest frame only)
  -> MediaPipe HandLandmarker: 21 points per hand, about 20 ms on the CPU
  -> features: finger gaps, hand size, lean, all measured in hand sizes
  -> gesture state machine per visible hand, wave detector, fist detector
  -> One Euro filter and acceleration curve
  -> SendInput (Win32, through ctypes)
```

- **Distance does not matter.** Every distance is divided by the size of the hand in the picture, from the wrist to the middle knuckle.
- **Pinches are judged against your own recent finger gaps,** so loose and tight pinches both work, and fast taps are not missed.
- **Index or middle finger** is decided over the whole pinch, by a small neural network trained on your hand in the finger lesson. It runs in NumPy, with no extra libraries.
- **Movement is relative,** like a touchpad, so the hand can rest on the desk and the wrist does the work.
- **Safety:** losing the hand releases a held button, a hand entering or leaving the picture never clicks, and a stalled camera releases everything after 500 ms.
- **Threads:** tracking, the dot, the tray and hotkey, scrolling and updates each have their own, so a busy window can never hold up the pointer or the hotkey.

The [design](docs/DESIGN.md) and the [decisions](docs/DECISIONS.md) explain why it is built this way, with measurements.

## Performance

Measured on an Intel Core Ultra 5 225U laptop with its built-in camera.

| | Value |
|---|---|
| Tracking rate | 30 FPS |
| Delay from camera frame to tracking result, median | 20 to 25 ms |
| CPU while tracking, whole processor | 5 to 8% |
| CPU with no hand in view for 10 s | about 1% |
| CPU while switched off | 0.2% |
| Installer / installed size | 65 MB / 248 MB |

## Configuration

Everything can be changed in Wisp's window. All settings, about 60 in total, are stored in `%APPDATA%\Wisp\settings.toml`, and only the ones that differ from the defaults are written. For example:

```toml
hand = "right"          # "either", "left" or "right"
speed = 1.2             # pointer speed
scroll_natural = false  # scroll like a mouse wheel
hotkey = "Ctrl+Alt+J"
updates = false         # do not look for new versions
```

The full list, with what each value does, is in [docs/GESTURES.md](docs/GESTURES.md) and [wisp/config.py](wisp/config.py).

## Privacy

Camera pictures are processed in memory and never written to disk or sent anywhere. The lessons and `--record` store hand positions only: 21 points per hand, as numbers. Errors are written to `%APPDATA%\Wisp\wisp.log`, without hand positions, and stay on your computer.

Wisp goes online for one thing, the update check. Every 6 hours Wisp asks this repository's GitHub releases for a newer installer. Nothing about you or your camera is sent. **Keep Wisp up to date** in Settings turns the check off. Downloads are only taken from this repository, and are checked against the SHA-256 that GitHub publishes for every file.

**Versions up to 0.2.0 also sent usage statistics to Google.** They came from [MediaPipe](https://github.com/google-ai-edge/mediapipe), the library that finds the hand: version numbers, the kind of system, times and speed, about once a minute while tracking. They held no pictures and no hand positions. This page wrongly said that there was no telemetry. Later versions block it, see [D67](docs/DECISIONS.md).

## Troubleshooting

| Problem | What to do |
|---|---|
| The camera does not start | Close other apps that use it. In Windows Settings, Privacy and security, Camera, allow desktop apps |
| Shaky pointer, or the hand is lost | More light on the hand, and sit a little closer. Run the setup again |
| Clicks with the wrong finger | Run **Teach Wisp your fingers** again, where you normally sit |
| A click does not register | Let go sooner, or raise **Time for a click** in Settings. A click is a pinch shorter than 0.8 seconds that stays in place |
| Text gets selected when you only want to move | After a click, wait half a second before you pinch to move |
| Desktops switch by themselves | Bring your hand back slowly after a wave, run **Teach Wisp your waves**, or turn waving off in Settings |
| Something else goes wrong | Choose **That was wrong** in the tray menu right away. It keeps your last 20 seconds of hand positions, never pictures, in `%APPDATA%\Wisp\recordings`. Nothing is sent. You can attach the file to an issue |
| Nothing happens in one program | Windows blocks simulated input in programs that run as administrator |
| A screen reader finds nothing in the window | Known, and not solved yet. The tray menu can be read |
| Anything else | Run `%LOCALAPPDATA%\Programs\Wisp\wisp-console.exe --doctor` and add its output to an [issue](https://github.com/yatinannam/wisp/issues) |

## Development

Requires Windows 11 and [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run python -m wisp             # the app
uv run python -m wisp --debug     # camera window with the tracked hand and live numbers
uv run pytest                     # no camera needed
```

| Command | Purpose |
|---|---|
| `--setup`, `--teach`, `--teach-waves` | The guided lessons |
| `--doctor` | Checks the camera, light, speed, settings and updates |
| `--debug --control --record NAME` | Works the real mouse and records hand positions for tests |
| `--measure 10` | Prints speed, delay and CPU use |
| `packaging\build.ps1` | Builds the app and the installer, see [docs/RELEASING.md](docs/RELEASING.md) |

The code is in [wisp/](wisp), one module per part: `camera`, `tracker`, `features`, `gestures`, `cursor`, `scroll`, `hand_wave`, `control`, `engine`, `app` and others. [docs/README.md](docs/README.md) lists all documentation, including the [work log](docs/WORKLOG.md) and the [tools](docs/TOOLING.md).

## Credits and licence

Wisp is [MIT licensed](LICENSE). It uses MediaPipe and its hand landmark model by Google, OpenCV, NumPy and CustomTkinter. [CREDITS.md](CREDITS.md) lists every library and project it builds on, with its licence.
