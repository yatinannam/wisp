# Decisions

Newest last. Each entry gives the options, the choice, the reason, and who made it. Do not rewrite old entries. Add a new one that replaces them.

## D1. How a drag starts

Date: 2026-12-19. Decided by: Yatin, on recommendation.

- Hold a pinch still, then move (original brief). Easy to learn, but pausing to aim starts a drag.
- **Tap, then pinch again and hold (chosen).** Works like a trackpad. A pause never becomes a drag.
- Thumb and middle finger held. Separate from moving, but a slow right click could turn into a drag.

## D2. When the first tap's click is sent

Date: 2026-12-19. Decided by: Claude, open to change.

- Send a full click straight away. Fastest click, but the next press counts as a double-click, so dragging a file opens it.
- **Press on the first release, and let go once the gesture is known (chosen).** Clean drags. A single click finishes up to 250 ms later.

Details are in [GESTURES.md](GESTURES.md). Judge the delay by feel at M3.

## D3. Stack

Date: 2026-12-19. Decided by: the brief.

Python with MediaPipe Tasks and Win32 calls. Alternatives are compared in [DESIGN.md](DESIGN.md).

## D4. Tray icon and global hotkey

Date: 2026-12-19. Decided by: Claude, open to change.

- `pystray` for the tray, `pynput` or `keyboard` for the hotkey. `pystray` and `pynput` are LGPL-3.0. `keyboard` is MIT, but its last release was in March 2020.
- **Direct Win32 calls: `Shell_NotifyIcon` and `RegisterHotKey` (chosen).** No extra licence terms and no keyboard hook. More code to write, so fall back to `pystray` if the tray takes too long.

## D5. Overlay toolkit

Date: 2026-12-19. Decided by: Claude, open to change.

- PySide6 Essentials: an 81.9 MB wheel, which would use up most of the 120 MB target.
- **tkinter (chosen).** Ships with Python.

## D6. Where the environment and builds live

Date: 2026-12-19. Decided by: Claude, open to change.

The repo sits in a OneDrive folder. The virtual environment and build output go in `%LOCALAPPDATA%\wisp`, so OneDrive does not sync or lock thousands of generated files.

## D7. Repository

Date: 2026-12-19. Decided by: Claude, with Yatin's go-ahead to fill in the details.

`yatinannam/wisp` on GitHub, private to start, MIT licence. Private because nothing works yet, and going public later is one setting. MIT because the project avoids GPL code and the brief prefers permissive licences.

`wisp` is already taken on PyPI by an unrelated package. This does not matter unless Wisp is published there.

## D8. Knowledge graph

Date: 2026-12-19. Decided by: Yatin (use Graphify). Setup by Claude.

- **Local code and headings pass only (chosen).** Free, runs on the machine, needs no API key.
- Full pass, which also sends docs to a language model. Worth revisiting when there are enough docs to make search slow.

Only `graph.json` and `GRAPH_REPORT.md` are committed. The rest of `graphify-out/` is ignored because it can be rebuilt, and one of those files contains a local user path.

## D9. No emojis

Date: 2026-12-19. Decided by: Yatin.

No emojis anywhere in the project. This covers code, interface text, docs, commit messages and pull requests.
