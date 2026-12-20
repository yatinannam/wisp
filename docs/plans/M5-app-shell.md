# M5 App shell

**Goal:** `python -m wisp` is a normal Windows app: a tray icon, a hotkey, a settings window and a small dot by the pointer. The camera picture is hidden unless asked for.

**Spec:** [BRIEF.md](../BRIEF.md) sections 5, 7 and 8, decisions D4, D5 and D55 to D58.

## Parts

- [x] `wisp/engine.py`: turns tracking on and off on its own thread. Knows nothing about windows.
- [x] `wisp/tray.py`: tray icon, menu, hotkey and single instance, on one thread that never waits for tracking.
- [x] `wisp/overlay.py`: the dot by the pointer, and short messages under it. Clicks go through it.
- [x] `wisp/settings_window.py`: on and off, settings, camera picture, gesture list, teaching.
- [x] `wisp/doctor.py`: `--doctor` checks the camera, the model, speed, light and Windows.
- [x] `wisp/app.py`: puts them together.

## Review focus

1. The hotkey must release a held button at once, even if tracking hangs.
2. Turning off must switch the camera light off.
3. Pressing the hotkey many times quickly must end in the right state.
4. A camera in use by another program must give a message, and turning on again must work later.
5. Starting Wisp twice must not track twice.
6. The dot must never take a click or the focus.
7. Restarting Explorer must bring the tray icon back.
