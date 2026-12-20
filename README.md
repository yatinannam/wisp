# Wisp

Control the Windows mouse with one hand in front of your laptop webcam. Pinch to move the pointer, tap your fingers to click, and pinch with your middle finger to drag.

**Status: early development. Moving, clicking and dragging work. Scrolling and pausing are not built yet.**

## What v1 will do

| Hand | Mouse |
|---|---|
| Pinch thumb and index, then move | Move the pointer |
| Tap thumb and index | Click |
| Tap twice | Double-click |
| Tap thumb and middle finger | Right-click |
| Pinch thumb and middle finger, then move | Drag |
| Wave an open hand left or right | Next or previous desktop |
| Two fingers up, move up or down | Scroll (not built yet) |
| Open palm for 1 second | Pause or resume (not built yet) |

## Try it

Needs Windows 11, a webcam and [uv](https://docs.astral.sh/uv/).

```
uv sync
uv run python -m wisp --debug --control
```

A window shows your camera with your hand outlined. Hold up either hand, pinch thumb and index finger, and move. Let go to reposition your hand. Tap thumb and index finger to click. Click the window and press Esc to close it.

If Wisp mixes up your index and middle finger, teach it your hand. It takes about 90 seconds, and each time builds on the last:

```
uv run python -m wisp --teach
```

If waves to switch desktops are missed, `uv run python -m wisp --teach-waves` fits them to you.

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
