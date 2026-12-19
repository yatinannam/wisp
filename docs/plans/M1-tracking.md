# M1 Tracking Implementation Plan

> Built in one session with superpowers:executing-plans. Tick each box when its check passes.

**Goal:** Show the live camera with hand landmarks, frame rate, delay and CPU, and prove the numbers and package size on the real laptop.

**Architecture:** A camera thread keeps only the newest frame. A feeder thread hands each new frame to MediaPipe in `LIVE_STREAM` mode, and results come back on a callback. The debug window only draws the latest frame and result, so drawing never slows tracking.

**Tech stack:** Python 3.11, `mediapipe` 1.5.0 (brings `opencv-contrib-python` and `numpy`), `cv2-enumerate-cameras` 1.4.0 (MIT, 0.2 MB), `pytest`, PyInstaller.

**Spec:** [DESIGN.md](../DESIGN.md), [DECISIONS.md](../DECISIONS.md) D11, [RESEARCH.md](../RESEARCH.md).

## Global constraints

- Camera frames are never written to disk, even in debug mode.
- No emojis anywhere.
- CPU only. Under 15% total CPU. Under 60 ms from hand to result at 30 FPS.
- All timing uses timestamps, not frame counts.
- The camera is chosen by name, and index 0 is never assumed.
- The environment and builds live in `%LOCALAPPDATA%\wisp`.

## Review focus

1. Camera already used by another app, or unplugged while running: a clear message, then reconnect without a restart. (Task 2)
2. A virtual camera listed first: the real camera is still chosen. (Task 2)
3. Dim room, camera drops to 15 FPS: a visible warning. (Task 1)
4. Tracking slower than the camera: old frames are dropped and delay does not build up. (Tasks 2 and 3)
5. Closing the window while a frame is being processed: clean exit, camera light off. (Tasks 3 and 4)

## Files

| File | Responsibility |
|---|---|
| `pyproject.toml`, `uv.lock` | Dependencies and test settings |
| `wisp/stats.py` | Frame rate, delay and CPU meters |
| `wisp/camera.py` | List, choose and read cameras |
| `wisp/tracker.py` | MediaPipe wrapper |
| `wisp/_unused.py` | Stand-ins for `matplotlib` and `sounddevice` |
| `wisp/models/hand_landmarker.task` | Hand model, Apache-2.0 |
| `wisp/pipeline.py` | Connects camera, tracker and meters |
| `wisp/debug.py` | Debug window and drawing |
| `wisp/__main__.py` | Command line |
| `packaging/wisp.spec`, `packaging/build.ps1` | Trial package |
| `tests/` | One test file per module, plus `test_repo_rules.py` |

### Task 1: Project setup and meters

**Produces:**
- `RateMeter(window_s=2.0)`: `.tick(now: float)`, `.rate(now: float) -> float`
- `DelayMeter(size=120)`: `.add(ms: float)`, `.median() -> float | None`, `.p95() -> float | None`
- `CpuMeter(clock, cpu_clock, threads)`: `.percent() -> float`, share of the whole processor since the last call
- `low_light_warning(camera_fps: float, running_s: float) -> str | None`

- [x] Tests: 30 ticks per second reads 30 within 0.5. A stalled camera falls to 0 within the window. Empty meters return `None`. 1 s of CPU time over 1 s with 14 threads is 7.1%. The warning appears below 24 FPS, but not in the first 3 s.
- [x] Implement, run `pytest`, commit.

### Task 2: Camera

**Produces:**
- `CameraInfo(index, name, is_virtual)`, `list_cameras() -> list[CameraInfo]`
- `choose_camera(cameras, wanted: str | None) -> CameraInfo`, raises `CameraError`
- `Frame(image, captured_at, number)`, image is BGR
- `Camera(info, width=640, height=480, fps=30, opener=None)`: `.start()`, `.next_frame(after: int, timeout: float) -> Frame | None`, `.latest() -> Frame | None`, `.status: str` (`"starting"`, `"running"`, `"lost"`), `.stop()`

- [x] Tests with a fake capture: only the newest frame is returned. `next_frame` waits, and times out with `None`. Ten failed reads set `"lost"` and reopen the camera. `stop()` releases the capture, also when called twice. A real camera beats a virtual one listed first. A name matches without case. An unknown name lists what is available.
- [x] Implement with Media Foundation first and DirectShow second, run, commit.

### Task 3: Tracker and pipeline

**Produces:**
- `Hand(points, handedness, score)`, `points` is a 21x3 `float32` array
- `TrackResult(frame_number, captured_at, finished_at, hand: Hand | None)`
- `Tracker(on_result)`: `.submit(frame: Frame)`, `.close()`
- `Pipeline(camera, tracker_factory=Tracker)`: `.start()`, `.snapshot() -> Snapshot`, `.stop()`

- [x] Tests: a blank frame gives `hand is None` with its own frame number. Two frames in the same millisecond do not raise. `submit` after `close` is ignored. With a slow fake tracker, the pipeline skips to the newest frame. Importing `wisp.tracker` does not load the real `matplotlib`.
- [x] Implement, check with MediaPipe's public test photo (kept out of the repo), run, commit.

### Task 4: Debug window and command line

**Produces:**
- `draw(image, result, lines: list[str]) -> image`, returns a new mirrored picture
- `python -m wisp --list-cameras`, `--debug`, `--measure SECONDS`, `--camera NAME`

- [x] Tests: `draw` does not change its input. Landmarks land on the mirrored side. `--list-cameras` prints names. A missing camera exits with code 2 and a message, not a traceback. No file in `wisp/` uses an image or video writing call. No tracked text file has an emoji.
- [x] Implement, run, commit.

### Task 5: Real measurements and package check

- [x] Run `--measure 10` on the laptop. Record camera FPS, tracking FPS, delay and CPU.
- [x] Build with `packaging/build.ps1`. Record size on disk and zipped. Run `--list-cameras` and a short `--measure` from the packaged app.
- [x] Update `RESEARCH.md`, `DESIGN.md`, `DECISIONS.md`, `TOOLING.md`, `WORKLOG.md`, `CREDITS.md` and both READMEs.
- [ ] Open the pull request, check it, and merge it into `main`.
