# Wisp

Control the Windows mouse with one hand in front of your webcam. Pinch to move the pointer, tap your fingers to click, and grab the page to scroll.

[**Download**](https://github.com/yatinannam/wisp/releases) · [Gestures](#gestures) · [Problems](#problems) · [Build it yourself](#build-it-yourself)

**Beta.** Everything works, but the controls are still being tuned.

## Install

Needs Windows 11 and a webcam.

1. Download `wisp-setup-<version>.exe` from the [releases page](https://github.com/yatinannam/wisp/releases) and run it. It installs for your user only and needs no administrator rights.
2. Windows may say *Windows protected your PC*, because the installer is not signed. Choose **More info**, then **Run anyway**. You can first compare the file with the SHA-256 in the release notes: `Get-FileHash wisp-setup-<version>.exe`. On PCs with Smart App Control on, Windows blocks it completely.
3. Start Wisp and hold up a hand.
4. In Wisp's window, start **Set up Wisp for you**, then **Teach Wisp your fingers**, from the place where you normally sit. They take about a minute each, and Wisp gets much better at telling your index and middle finger apart.

Wisp updates itself. A new version installs when you have not used Wisp for 10 minutes, when you quit it, or when you choose **Update** in its tray menu. Version 0.1.0 cannot do this yet, so install a newer one once by hand.

Uninstall it in Windows Settings, under Apps.

## Gestures

Either hand works.

| Fingers | Do this | What happens |
|---|---|---|
| Thumb and index | Pinch and move | Moves the pointer. Let go to bring your hand back |
| | Tap | Click. Tap twice to double-click |
| | Tap, then pinch again and move | Selects text, or drags |
| Thumb and middle | Pinch and move | Scrolls. Let go while moving to throw the page |
| | Tap | Right-click |
| | Pinch, hold for half a second, then move | Drags |
| Open hand | Wave left or right | Next or previous desktop |
| Fist | Hold for a second, then open | Pauses, or goes on |

- **A dot by the pointer** shows what Wisp sees: a ring when it is ready, and other shapes while you move, scroll or drag.
- **Ctrl+Alt+H** turns Wisp and the camera on and off.
- **The tray icon** beside the clock opens the settings. Right-click it to quit.

## Problems

| Problem | Try this |
|---|---|
| The camera does not start | Close other programs that use it. In Windows Settings, under Privacy & security, Camera, allow desktop apps to use it |
| It is shaky, or loses your hand | More light on your hand, and sit a little closer |
| It clicks with the wrong finger | Teach it your fingers again |
| Nothing happens in one program | Windows blocks Wisp in programs that run as administrator |
| Something else | Run `wisp-console.exe --doctor` in `%LOCALAPPDATA%\Programs\Wisp`, and [open an issue](https://github.com/yatinannam/wisp/issues) with what it says |

## Private and free

Everything happens on your computer. Camera pictures are never saved and never leave it. There are no accounts and no telemetry.

The only thing Wisp does online is look for new versions on this project's GitHub page, every 6 hours. Nothing about you or your camera is sent, and **Keep Wisp up to date** in Settings turns it off.

## Build it yourself

Needs [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run python -m wisp
```

[docs/TOOLING.md](docs/TOOLING.md) has more commands, and [docs/RELEASING.md](docs/RELEASING.md) explains the installer. [docs/README.md](docs/README.md) lists all documentation, including the [decisions](docs/DECISIONS.md) and the [gesture specification](docs/GESTURES.md).

## Licence

[MIT](LICENSE). [CREDITS.md](CREDITS.md) lists the work of others that Wisp uses.
