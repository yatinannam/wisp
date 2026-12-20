# Wisp

Control the Windows mouse with one hand in front of your laptop webcam. Pinch to move the pointer, tap your fingers to click, and grab the page with your middle finger to scroll.

**Status: early development. The gestures and the app work. There is no installer yet.**

## What v1 will do

| Hand | Mouse |
|---|---|
| Pinch thumb and index, then move | Move the pointer |
| Tap thumb and index | Click |
| Tap twice | Double-click |
| Tap, then pinch again and move | Select text, or drag |
| Tap thumb and middle finger | Right-click |
| Pinch thumb and middle finger, then move | Scroll. Let go while moving to throw the page |
| Pinch thumb and middle finger, hold for half a second, then move | Drag |
| Wave an open hand left or right | Next or previous desktop |
| Fist for 1 second, then open | Pause or resume |

## Try it

Needs Windows 11, a webcam and [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run python -m wisp
```

Hold up either hand, pinch thumb and index finger, and move. Let go to reposition your hand. Tap thumb and index finger to click.

- **A dot by the pointer** shows what Wisp sees: a ring when it is ready, and other shapes while you move, scroll or drag.
- **Ctrl+Alt+H** turns Wisp and the camera on and off.
- **The tray icon** opens the window, which has the settings and a list of all gestures. Right-click it to quit.
- **Teach Wisp your fingers** in the window if it mixes up your index and middle finger, and your waves if it misses them.

Windows blocks Wisp in programs that run as administrator.

See [docs/TOOLING.md](docs/TOOLING.md) for more commands.

## Principles

- **Private.** Camera frames are never saved and never leave the machine.
- **Offline and free.** No accounts, paid services or telemetry.
- **Light.** Designed for an ordinary laptop CPU with no graphics card.
- **Predictable.** Avoiding accidental clicks matters more than adding gestures.

## Documentation

Start with [docs/README.md](docs/README.md). The [work log](docs/WORKLOG.md) shows current progress.

## Licence

[MIT](LICENSE). Third-party work is listed in [CREDITS.md](CREDITS.md).
