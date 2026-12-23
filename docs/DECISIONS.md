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

## D10. Design approved

Date: 2026-12-19. Decided by: Yatin.

`DESIGN.md` and `GESTURES.md` are approved, including the slightly delayed single click in D2.

## D11. Tracking library and package size

Date: 2026-12-19. Proposed by: Claude. Confirm with the features table.

- **MediaPipe with OpenCV, trimmed (chosen).** 91 MB zipped, 239 MB on disk. Least code to write. Tracking takes about 25 ms.
- ONNX Runtime with the same kind of models. 71 MB zipped, 192 MB on disk. The main model takes about 7 ms on two threads, but Wisp would have to do the cropping and decoding itself.

`tracker.py` hides which one is used. Switch to ONNX Runtime if M1 or M2 misses the 60 ms target. This reads the 120 MB target as the size of the download, not the installed size.

## D12. What happens when the hand is lost for a moment

Date: 2026-12-19. Proposed by: Claude. Confirm with the features table.

- Release everything at once, as `GESTURES.md` says now. Safest, but one bad frame ends a drag.
- **Freeze for 150 ms, then release (proposed).** A drag survives a short gap. VYRA uses 350 ms, but has not been tested with a real camera, so start shorter.

`GESTURES.md` changes only once this is confirmed.

## D13. Keep Windows from slowing Wisp down

Date: 2026-12-19. Decided by: Claude, based on measurements.

- Leave the default. Saves some battery, but tracking takes about 55 ms, which misses the latency target.
- Raise the process priority as well. No measurable gain.
- **Block the background slowdown while tracking (chosen).** Tracking takes 9 ms, and CPU use drops from about 8% to 2.4%. Normal behaviour returns when tracking stops.

M4 should also allow the slowdown while idle, to save battery.

## D14. D11 and D12 confirmed

Date: 2026-12-19. Decided by: Yatin.

MediaPipe with OpenCV stays, and a briefly lost hand gets 150 ms before buttons are released. `GESTURES.md` now says so. At 9 ms, there is no speed reason left to move to ONNX Runtime.

## D15. Merging

Date: 2026-12-19. Decided by: Yatin.

Finished work is always merged into `main`. Each milestone still gets its own branch and pull request, which is merged once its checks pass.

## D16. Hand model in the repo

Date: 2026-12-19. Decided by: Claude, open to change.

- Download the model during setup. Keeps the repo small, but setup needs the internet and can break if the address changes.
- **Commit the 7.8 MB file (chosen).** Works offline, and every build uses the same model. It is Apache-2.0.

## D17. Listing cameras by name

Date: 2026-12-19. Decided by: Claude, open to change.

- Call Media Foundation directly. No dependency, but a fair amount of code.
- **`cv2-enumerate-cameras` (chosen).** MIT, 0.2 MB, and its numbers match OpenCV's. A camera without USB hardware IDs is treated as virtual.

## D18. The knowledge graph is not committed

Date: 2026-12-19. Decided by: Claude, open to change. Replaces the last paragraph of D8.

- Commit the graph and its report. A fresh clone has them at once, but the report contains the latest commit's ID, so it is out of date as soon as it is committed. The leftover changes blocked switching branches after the M1 merge.
- **Keep it on each machine (chosen).** The git hooks refresh it, and a new clone builds it with one command.

## D19. Track one hand

Date: 2026-12-19. Decided by: Claude, based on measurements. Open to change.

- Watch for two hands and pick the right one. Always finds the chosen hand, but takes 17 ms per frame, not 8 ms, whenever only one hand is visible.
- **Watch for one, and ignore it if it is the wrong one (chosen).** If the other hand is seen first, the debug window says it is being ignored, and the chosen hand is found once the other one leaves.

The default is the right hand. `--hand left` and `--hand either` change it.

## D20. How the pointer is moved

Date: 2026-12-19. Decided by: Claude.

- Send relative moves. Windows would add its own pointer speed and acceleration on top of Wisp's.
- **Send exact positions (chosen).** Wisp controls the speed fully. Each pinch starts from where the pointer is, so the real mouse and Wisp can be mixed.

## D21. Small steps between camera frames

Date: 2026-12-19. Decided by: Claude. Judge by feel with the `g` key.

- Jump to each new position. Least delay, but only 30 steps a second, which can look choppy.
- **Glide there in three steps (chosen).** About 64 steps a second in testing. The last step lands 16 ms later.

## D22. Telling a fist from a pinch

Date: 2026-12-19. Decided by: Claude, based on public test photos.

In a fist, the thumb rests on the index finger at 0.20 hand sizes, which is under the 0.25 pinch limit. A pinch therefore cannot start while the index finger is curled, or until the hand has opened after a fist. Once a move has started, curling the finger does not end it.

## D23. Either hand can be used

Date: 2026-12-19. Decided by: Yatin, after trying M2. Replaces D19.

Wisp watches both hands. The first one to pinch controls the pointer until it lets go, and the other is ignored meanwhile. Tracking takes 17 ms with a hand in view, up from 8 ms, and total CPU is about 4%. `--hand left` or `--hand right` still limits it to one.

## D24. No waiting before a pinch

Date: 2026-12-19. Requested by: Yatin, after trying M2. Values by Claude.

- Keep the 300 ms wait. Safest, but noticeable every time the hand comes back.
- **Be ready after 100 ms, and remember a pinch made before that (chosen).** The hand must still have been open for 60 ms first, so a hand sliding in already pinched does nothing.

For M3: a stray pointer move is harmless, but a stray click is not. Clicks may need the hand to have been in view for longer. That check can be invisible, because it would only reject taps made right after the hand appears.

## D25. Less arm movement

Date: 2026-12-19. Requested by: Yatin. Values by Claude, to be tuned by feel.

The pointer speeds up sooner and goes further: `fast_gain` 1.5 to 2.2, `fast_above` 4.0 to 2.5, `slow_gain` 0.25 to 0.3. A 9 cm movement in under half a second now crosses the whole screen. Slow movement stays nearly as precise as before.

## D26. Tuned settings are saved

Date: 2026-12-19. Decided by: Claude. Planned for M5, done now because tuning was lost at every restart.

Changes made with the tuning keys are saved to `%APPDATA%\Wisp\settings.toml`. Only values that differ from the defaults are stored, so better defaults still arrive. Wrong values are skipped with a message, and a broken file is moved aside, not deleted.

## D27. Extra checks before a click

Date: 2026-12-19. Decided by: Claude.

A tap is not a click when the hand appeared less than 300 ms ago, or when the thumb, index or middle fingertip is outside the picture. Both happen mostly while a hand enters or leaves. Moving the pointer is not affected. This settles the open point in D24.

## D28. Releasing a button when tracking stops

Date: 2026-12-19. Decided by: Claude.

If the camera freezes in the middle of a drag, no results arrive, so the gesture rules never get a chance to let go. A separate watchdog releases the button after 500 ms without a result, and the hand must open before it can pinch again. The button is also released when the window closes, on errors and on normal exit. If Windows itself kills Wisp during a drag, nothing can run, and one real click clears the stuck button.

## D29. Recording hand positions

Date: 2026-12-19. Decided by: Claude. The brief lists it for v1.1, but tuning taps needs it now.

`--record NAME` saves landmark numbers to `%APPDATA%\Wisp\recordings`. It never saves pictures, and it only runs when asked for. Recordings stay on the machine unless Yatin chooses to add one to the tests.

## D30. Movement decides what a pinch is

Date: 2026-12-19. Decided by: Claude, from a recording of Yatin's hand.

- Decide by time. A 0.2 second limit missed all ten deliberate taps, which took 0.46 to 0.66 seconds. A longer limit would make every move start late.
- **Decide by movement (chosen).** Taps stayed under 0.06 hand sizes and real moves nearly all went over 0.10. Moves and drags now start as soon as the hand moves.

The cost: a nudge of less than 0.07 hand sizes, about 6 mm, counts as a tap. Small corrections have to go a little further and back.

## D31. Send clicks once they are certain

Date: 2026-12-19. Decided by: Claude. Replaces D2.

- Press at the first release and let go later (D2). Windows only accepts a double-click within 500 ms, and Yatin's double taps take 0.6 to 0.9 seconds, so they would arrive as two clicks.
- **Send nothing until the gesture is clear, then send it complete (chosen).** Double-clicks work at any speed, and the button is only ever held during a drag. A click still finishes about a quarter of a second after the tap. The press itself now comes at the end of that wait instead of the start.

## D32. Judge finger opening by context

Date: 2026-12-19. Decided by: Claude, from the same recording.

One fixed limit cannot work. Between quick taps the fingers opened to only 0.29 to 0.42, and a loose pinch during a move wobbled up to 0.61 for a frame. Wisp is now sensitive right after a tight, still pinch, and patient while moving.

## D33. Even out frame times

Date: 2026-12-19. Decided by: Claude, from the same recording.

The camera takes 30 even pictures a second, but in real use they arrived 48, 48 and 2 ms apart. Acceleration saw a hand that stopped and raced. Wisp now works out when each picture was really taken, and asks Windows for finer timers while tracking. Pointer movement in the replay is about a third less uneven.

## D34. Do not correct for hand rotation

Date: 2026-12-19. Decided by: Claude, from the same recording. Open to change.

Yatin reported that turning the hand disturbs the movement. In 55 recorded strokes the hand turned only about 2 degrees per stroke, and undoing the turn made the strokes no straighter. Following the pinch point instead of the palm did not help either. The likelier causes were the uneven frame times, pinches breaking off, and slips on release, which are fixed. If it still feels wrong, record it again and look at the worst moments.

## D35. The camera window stays, and stays live

Date: 2026-12-19. Requested by: Yatin.

Wisp should be able to control everything on the screen, its own window included, and the camera picture should stay visible for now. Windows freezes a program while its title bar is held, so Wisp now moves its window itself. M5 replaces this window with a smaller one that can be hidden.

## D36. Drag with the middle finger, click at once

Date: 2026-12-19. Decided by: Claude, after Yatin left the choice of gestures open. Replaces D1 and D31.

- Keep tap-then-pinch for dragging. Every click has to wait 0.22 seconds to see whether a second pinch follows.
- **Pinch with thumb and middle finger and move to drag (chosen).** Each finger pair now has one tap and one movement, and nothing has to wait. The old worry was that a slow right-click could become a drag. Since movement decides now and not time, it cannot.

## D37. Compare finger positions with each other

Date: 2026-12-19. Decided by: Claude, from two recordings. Replaces D32.

Yatin had to open the hand and wait before tapping again. During quick taps the fingers rested only 0.28 to 0.35 apart, which fixed limits did not count as open. Wisp now looks at how far the gap rose or fell. The rules are in `wisp/pinch.py`.

## D38. Raise Windows' double-click limit while in control

Date: 2026-12-19. Decided by: Claude. Open to change.

- Send two extra clicks for slow double taps. Works for files, but tapping a "next" button twice would press it three times.
- Leave the limit at 0.5 seconds. Slow double taps become two separate clicks.
- **Raise the limit to 0.8 seconds while Wisp has control (chosen).** Every tap stays exactly one click. This also affects the real mouse during that time. The person's own setting is restored at the end. Setting `double_click_ms` to 500 turns it off.

## D39. Follow a point nearer the wrist

Date: 2026-12-19. Decided by: Claude. Adds to D34.

The pointer followed a point close to the knuckles, which swings when the hand tilts at the wrist. It now follows the point halfway between wrist and knuckles. In the second recording this cut the movement caused during turns by about 14%. That is a small gain, so some effect of turning will remain.

## D40. Judge the finger over the whole pinch, then lock it

Date: 2026-12-19. Decided by: Claude, from a third recording.

Yatin found that index and middle finger pinches get mixed up, depending on the angle of the hand. In the recording, 15% of pinches showed the other finger closer at some point, and Wisp switched as soon as one frame did. Looking at the whole pinch, they split clearly into two groups, with about 10% near the border. Wisp now lets every frame vote and settles the finger when movement starts.

## D41. Train on the person's own hand

Date: 2026-12-19. Suggested by: Yatin, who asked whether existing models or data could be used. Details by Claude.

- Use an existing model as it is. The best match, Mausely's, found 62% of labelled index taps and none of the middle finger taps in Yatin's recording. See [RESEARCH.md](RESEARCH.md).
- Train on public photos. No suitable set has middle finger pinches from a webcam.
- **Reuse Mausely's hand measurements, and train a small model on the person's own hand (chosen).** A one-minute session covers different angles. Training takes under a second, needs no new library, and nothing leaves the computer.

The session tests itself on two lessons it did not learn from. The model is only used if it is right at least 90% of the time and no worse than judging by distance.

## D42. Follow the pinch, not the palm

Date: 2026-12-20. Decided by: Claude, from four recordings. Replaces D39 and the palm part of research question 1.

Yatin rests the hand while moving the pointer, and up and down movement was then poor. With a resting wrist, the point Wisp followed moved only 18% as far as the fingertips in the latest recording. D39 had made this worse by moving that point towards the wrist.

- Follow the palm. Steady when the hand tilts, but ignores a resting hand.
- **Follow the pinch (chosen).** In the same recordings the pointer now travels 9 times further during these movements, and shakes slightly less when held still (5 pixels, down from 6).

The cost: tilting the hand moves the pointer more than before. That is now how it is steered. `k` switches back to the palm.

Using the camera's depth estimate for hidden up and down movement was also tried. It was too noisy, and only one such moment turned up in all recordings.

## D43. Wave to switch desktops

Date: 2026-12-20. Requested by: Yatin. Limits by Claude, from recordings.

Waving left goes to the next desktop, like a touchpad swipe. The limit sits well above anything seen in 950 seconds of normal use, so accidental switches should be rare. `wave_left` swaps the direction, and `waves` turns it off.

## D44. Training adds up

Date: 2026-12-20. Requested by: Yatin ("could be trained more").

Each `--teach` session now builds on the earlier ones, up to the last six. Two lessons were added for a resting wrist. A session that fails its test is not kept, so it cannot spoil later ones. The test always uses new movements from the current session.

## D45. Look past the blur in a wave

Date: 2026-12-20. Decided by: Claude, from a recording of Yatin's waves. Replaces the limits in D43.

Yatin's waves were often missed, or switched the wrong way. At that speed the camera loses the hand for 3 to 10 frames. The first version threw the wave away at that gap, and then took the hand coming back for a wave in the other direction. It now joins both sides of the gap, if the hand was clearly on its way before it.

Checked on the recordings: 17 waves noticed where the first version noticed 8, and none in 950 seconds of normal use. The recording has no labels, so how many waves were really meant is not known.

## D46. A guided session for waves

Date: 2026-12-20. Suggested by: Yatin, who offered to be recorded.

`--teach-waves` asks for each hand and direction in turn. This gives the first recording where the right answer is known, fits the limit to the person, and shows how many waves were noticed for each hand and direction. It is saved as `recordings/waves.json`, hand positions only.

## D47. A wave is a flick of the wrist

Date: 2026-12-20. Decided by: Claude, from Yatin's guided wave session.

The session has 20 waves with a known hand and direction. Wisp noticed none of them. Yatin waves from the wrist: the palm moves 0.1 to 1 hand size, and the fingertips up to 4. Wisp only watched the palm.

It now watches the fingertips and which way the hand leans. Moving the whole hand still works.

| | Before | Now |
|---|---|---|
| Waves noticed, of 20 | 0 | 16 |
| Switches the wrong way in the session | 0 | 0 |
| False waves in 950 seconds of normal use | 0 | 0 |

The same 16 are found with limits from 0.7 to 1.1 times the default. The rules were chosen on these same recordings, so expect somewhat less in real use. The four that were missed moved the fingertips less than 0.75 hand sizes, or were the first of their part.

Cost: after a wave, the opposite direction needs a pause of 1.5 seconds.

## D48. A fist pauses, not an open palm

Date: 2026-12-20. Decided by: Claude, from the recordings. Yatin left the choice of gestures open. Changes the brief.

- Open palm for 1 second, as in the brief. An open hand is also how you wait between pinches, and how you wave. It would have paused Wisp 7 times in 20 minutes of normal use, and 7 times in the one-minute wave session.
- Fist for 1 second. Once in the same 20 minutes, by a resting hand.
- **Fist for 1 to 3 seconds, then open (chosen).** Never in those recordings. Cost: the pause comes when the hand opens, so the window says "Open your hand to pause" while the fist is held.

Idea for the fist: Mausely, MIT.

## D49. Scrolling like a joystick, in step with the camera

Replaced by D51 on the same day.

Date: 2026-12-20. Decided by: Claude. The joystick comes from the brief.

- The page follows the fingers, as on a touchpad. Feels direct, but long pages need many strokes.
- **The distance from the start point sets the speed (chosen).** One small movement is enough for a long page.

Wheel steps are sent with every camera result, 30 times a second. A separate thread could send more, but would need its own protection against a camera that stops. Worth adding if scrolling looks choppy.

## D50. Rest when no hand is visible

Date: 2026-12-20. Decided by: Claude. Completes D13.

After 10 seconds without a hand, Wisp looks 5 times a second and lets Windows slow it down. CPU use fell from 3.5% to 1.0% of the whole processor. The camera keeps running at 30 FPS, because restarting it takes longer than the fifth of a second a new hand now has to wait.

## D51. Grab the page to scroll

Date: 2026-12-20. Decided by: Claude, after Yatin found two-finger scrolling rough and unreliable. Yatin left the choice of gestures open. Replaces D49 and changes the brief.

The sixth recording shows why it failed:

- Yatin moved two fingers in quick strokes, as on a touchpad. Wisp expected a joystick.
- The strokes bend the fingers, so the pose was lost in the middle of them. Wisp started scrolling 62 times in 277 seconds, mostly for less than a second.
- The pose also appeared by accident, which scrolled when nobody meant to.

Options:

- Keep two fingers and follow their strokes. The pose would still break, and bringing the fingers back would scroll back.
- Make a fist to grab the page. Clear, but a fist already pauses, and resting hands make them too.
- Pinch with the ring finger. Telling the index and middle finger apart was already hard.
- **Pinch thumb and middle finger and move (chosen).** Pinches stay tracked while the hand moves, and opening the fingers makes it clear when a stroke ends.

Cost: dragging used that movement, and now needs the pinch to be still for half a second first, like a long press on a phone. Scrolling is far more common than dragging. Right-click taps are nearly all shorter than 0.35 seconds, so they are not affected.

A separate thread sends the wheel steps, up to 120 times a second. It stops by itself, so a camera that freezes cannot leave a page scrolling.

## D52. Tap, then pinch and move to select

Date: 2026-12-20. Decided by: Claude, after Yatin found selecting text hard. Brings back the idea of D1.

Yatin kept trying to select with a double tap of the index finger, as on a touchpad. Wisp moved the pointer instead. Holding the middle finger first does select, but is not what the hand reaches for.

- Only the middle finger drags, as before. One rule fewer, but it has to be learned.
- **A tap, then a pinch within 0.4 seconds that moves, also drags (chosen).** The middle finger keeps working too.

Cost: moving the pointer within 0.4 seconds of a click now drags. In the sixth recording that would have happened 5 times in 277 seconds, and it is not known whether those were meant. `select_ms` sets the time.

The first click is still sent at once, so clicks did not get slower. D1 had to delay them.

## D53. A near tie is the middle finger

Date: 2026-12-20. Decided by: Claude, after Yatin got left clicks when pinching with the middle finger.

Three of the left clicks in the eighth recording were middle finger pinches. In one, the trained model was sure of the index finger although the middle finger was closer. In the other two it was nearly undecided.

Tested on 3360 labelled frames from two teaching sessions, training on one and testing on the other:

- In index finger pinches, the middle finger was practically never the closer one. So that now overrules the model.
- Asking for a verdict above 0.35 and not 0 cuts middle finger pinches taken for the index finger from 1.2% to 0.3%. Index finger pinches taken for the middle finger go from 0 to 0.3%. Wisp uses 0.3.
- Adding the distance to the model's verdict as a second opinion was worse, except with a very small weight.

## D54. Sharper picture and a steadier point for distant hands

Date: 2026-12-20. Decided by: Claude, after Yatin found Wisp less smooth from further away.

| Measure | Effect |
|---|---|
| 1280x720 in place of 640x480, on a test photo | Pinch point shakes 2 to 21% less, finger gap 21 to 26% less. CPU 6.9% in place of 4.8%. |
| Following six joints in place of two fingertips, on recordings | Shakes 27% less from far away. Travels 9% less, so the speeds were raised to match. |
| Smoothing that allows for hand size, simulated | The pointer trails by 10 ms in place of 16 from far away. |

Lower confidence limits for MediaPipe were tried on the test photo and made no difference.

Not solved: tracking loses a hand of 0.16 to 0.18 frame heights in 9% of frames, against 1 to 4% for larger ones. The test photo does not show this, so it has to be checked with a real hand.

## D55. CustomTkinter for the window

Date: 2026-12-20. Decided by: Claude. Adds to D5.

- Plain tkinter. Nothing to add, but it looks dated and needs work on sharp displays.
- A web page in a browser engine. Looks best, but adds a browser or a local server.
- **CustomTkinter (chosen).** 0.3 MB, MIT, follows light and dark mode and display scaling. Uses the tkinter that is already there.

Its package page names CC0 as the licence and its licence file says MIT. Both are permissive.

## D56. The dot is drawn by Wisp itself

Date: 2026-12-20. Decided by: Claude. Changes D5, which had tkinter for this.

tkinter can only make whole pixels transparent, which gives rough edges. Windows can blend each pixel, through `UpdateLayeredWindow`. The dot has its own thread, so a busy window cannot hold it up. States differ in shape and not only in colour.

## D57. Off means the camera is off

Date: 2026-12-20. Decided by: Claude.

The hotkey and the switch close the camera, so its light goes out. Turning on again took 0.3 seconds. Pausing with a fist keeps the camera open, because Wisp has to see the next fist.

The hotkey releases a held button before anything else, on a thread that never waits for tracking.

## D58. Lessons run as a separate program

Date: 2026-12-20. Decided by: Claude.

A lesson needs the camera for itself and has a window of its own kind. The app turns off, starts `wisp --teach`, shows its last line, and turns on again.

## D59. Release like Island

Date: 2026-12-20. Asked for by: Yatin.

Anyone should be able to download Wisp from GitHub, as with Yatin's project Island: an installer for the current user without administrator rights, the SHA-256 in the release notes, and an explanation of the SmartScreen warning. Before that, all controls get one more round of tuning and debugging together.

## D60. An NSIS installer, and two programs in one folder

Date: 2026-12-20. Decided by: Claude, after Yatin asked for a version that a friend can test.

- A zip file. Nothing to build, but people have to unpack it and find the right file among hundreds.
- Inno Setup, as in the brief. Would have to be installed first.
- **NSIS (chosen).** Free, under the zlib licence, already on this computer through Island, and Island's users know how its installers behave. 65 MB to download, 248 MB installed.

The installer works without administrator rights. It empties only its own folder, whatever the command line says. It asks a running Wisp to quit, so the button and the camera are released properly, and it renames the old folder before deleting it, so an update either happens completely or not at all.

`Wisp.exe` has no console, so it could not print anything. `wisp-console.exe` is the same program with one.

## D61. A window that can be worked with a hand in the air

Date: 2026-12-20. Asked for by: Yatin, who wanted the settings more refined. Designed by a design agent, checked by Claude.

- The status comes first: Wisp's ring, large, on a panel that is teal, grey, orange or red, always with words.
- Three pages on the left: Home, Gestures and Settings. Every gesture has a hand drawn in code, with the fingers that matter in colour.
- Numbers have minus and plus buttons. Dragging a slider is the hardest thing to do with a hand in the air.
- Whole rows can be clicked. Going back to the defaults can be undone.
- The hotkey can be changed. Shift with a single letter is refused, because nobody could type that capital any more.

The controls and drawings are in `wisp/widgets.py`.

## D62. Setup in place of a calibration wizard

Date: 2026-12-21. Decided by: Claude. Changes item 7 of the brief.

The brief asked for the comfortable hand zone, the pinch limit and the sensitivity. Most of that has since been solved without one: movement is relative to where the pinch starts, pinches are judged against the gaps just before, and the finger lesson learns each hand. What still differs from person to person:

- **Where they sit, and the light.** A distant hand shakes more, and a dark room slows the camera.
- **How tightly they pinch.** Yatin's tight pinches measured 0.09 to 0.14 hand sizes, well under the limit of 0.25. Someone whose fingers close less would be missed.
- **How far they move comfortably.** The default speed suits Yatin.

The setup checks the spot, asks for 5 index and 3 middle finger taps, and replays them with pinch limits from 0.25 to 0.34. It keeps the tightest limit that finds the most taps without extra clicks. Then the person sweeps a pinched hand as far as is comfortable, and the speed is set so that one relaxed sweep crosses the screen: 2 hand sizes gives the default speed of 1.

Options:

- One wizard for everything, the finger lesson included. Over 2 minutes before anything works.
- **A short setup, with the finger lesson offered after it (chosen).** A minute, and each part can be repeated alone.

Not checked with a real hand yet. The reach of 2 hand sizes for Yatin is an estimate, because the recordings that could have measured it were deleted with the app.

## D63. Wisp updates itself from GitHub

Date: 2026-12-21. Asked for by: Yatin, like Island. Changes "offline" in the design.

Wisp now goes online for one thing: it looks for new versions on its GitHub page, and downloads them. GitHub sees an ordinary download from the person's computer. Nothing about the person or the camera is sent. A switch in Settings turns it off.

- Download only, and let the person run the installer. Simple, but most people would stay on old versions.
- **Install by itself when nobody uses Wisp (chosen).** As in Island: after 10 minutes without a hand in view and with the window closed, on quitting, or from the tray menu. An update never interrupts someone in the middle of using it.

Safety, as in Island: only installers from Wisp's own GitHub page are taken, their size must make sense, and the SHA-256 that GitHub publishes for each file must match. Anything else is thrown away. The installers are not signed, so a stolen GitHub account could still publish a harmful one. Signing would close that gap, and costs money.

Only the installed app updates itself. Running from source does not.

## D64. The dot is placed from the real pointer

Date: 2026-12-21. Asked for by: Yatin, who wanted the dot and its spacing checked. Designed by a design agent, checked by Claude.

The dot sat a fixed 16 pixels from the pointer, scaled with the display. Windows keeps the pointer at 32 pixels at 125%, so the dot floated about two lines of text below the tip. With the larger pointers in Windows' accessibility settings, the pointer covered it.

- **Placement:** Wisp now reads the pointer that is showing, finds which of its pixels can be seen, and puts the dot just clear of them, 3 pixels at 100%. The shape is measured once per pointer. Near the right or bottom edge of the screen the dot moves to the other side, and only moves back with room to spare, so it does not flicker between sides.
- **Size:** larger pointers make the dot larger by the square root, so a pointer twice as big gives a dot 1.41 times as big.
- **Ready and pinched** look different on any background: a ring with a see-through middle while ready, and a smaller solid dot while pinched, as if the ring closed.
- **Messages:** the dot sits in the round end of an opaque label, in Segoe UI Variable semibold. Messages wider than 260 pixels break into two lines.

| | Before | After |
|---|---|---|
| Gap between arrow and dot, 125% | 21 px | 7.6 px |
| Pixels of the dot covered by a large pointer | up to 98 | 0 |
| Width of a 60-character message | 470 px | about 260 px |
| Contrast of message text | 13.7 to 17.1 | 17.3 |

Not tested: screens with different scaling side by side.

## D65. Of two hands in one place, the larger is real

Date: 2026-12-22. Decided by: Claude.

The tracker sometimes finds a second hand on top of the real one: about half its size, usually with the other side's label, and with open fingers. Wisp already drops one of two hands that are closer than half a hand size, but it kept the one with the higher score. The ghost sometimes scored 0.01 higher. Its open fingers then looked like letting go, which clicked.

- Keep the higher score. Both often score 0.97 to 0.99, and then it is close to chance.
- Keep the one most like the hand a moment ago. Also works, but every hand then needs a history, and it fails if the ghost comes first.
- **Keep the larger (chosen).** In all 32 frames with two hands in the setup recording, the ghost was 0.38 to 0.62 times the size of the real hand.

In that recording the ghost caused 7 clicks. Now it causes none. In the 152 seconds of normal use after it, a ghost showed up in 98 of 4561 frames. The clicks there are the same with both rules, and the pointer and scrolling differ slightly.

The finger lesson also learns from the larger hand now.

## D66. The setup measures what people really do

Date: 2026-12-22. Decided by: Claude. Changes D62.

The first setup with a real hand noticed 2 of 8 pinches and set the speed to 1.55. Both were wrong:

| What happened | What it did | Now |
|---|---|---|
| Yatin held each pinch while the bar was green, 1.2 seconds. A click must be shorter than 0.8 | Not counted | The bar is green for 0.6 seconds. Holding still counts as noticed, and the result says to let go sooner |
| The first answer came 2 seconds after the cue | Too late | Anything until the next cue counts |
| The sweep was done with an open hand. Only 40 of 346 frames looked pinched | Reach 1.3 hand sizes, so speed 1.55 | The whole hand is measured: reach 2.8, speed 0.70 |
| Nobody in front of the camera | Setup counted as done | Nothing is saved |

The same recording now gives 6 of 8. One of the other two was made with the wrong finger. In the other the hand moved while it was held, which scrolls.

The finger lesson also blamed the person when judging by distance did better than the lesson, 99% against 94%. It now says that nothing needs to change.

## D67. MediaPipe's statistics are blocked

Date: 2026-12-23. Decided by: Claude, after a security review asked for by Yatin.

MediaPipe 1.5.0 sends usage statistics to Google about once a minute while tracking runs. It has no setting for it, and says the developer must get consent. Wisp's README had promised that there was no telemetry.

- Ask people for consent. Little work, but it gives up a promise.
- An older MediaPipe. Reported to be clean, but years of fixes would be lost.
- Build MediaPipe without it. Long, and again for every version.
- **Replace the functions it sends with, inside Wisp's own process (chosen).** MediaPipe reaches the internet through nine functions of Windows' WinINet library and nothing else. Before tracking starts, Wisp points those nine at functions that do nothing. The file on disk is not changed.

Opening a session has to look successful, because MediaPipe ends the whole program otherwise. The sending itself always fails, and MediaPipe carries on.

Checked: 70 seconds of tracking, longer than the time to the first report, made no connection. If the nine functions are not found, Wisp refuses to track. If a new MediaPipe uses other functions, `tests/test_statistics.py` fails.

## D68. A stricter updater

Date: 2026-12-23. Decided by: Claude, after the same review. Extends D63.

| Before | Now |
|---|---|
| The installer was checked after the download, and could be exchanged while it waited | Checked again just before it runs, while nobody else can change the file |
| It waited in TEMP, where other programs on some computers can write | It waits in `%LOCALAPPDATA%\Wisp\updates` |
| A release that was withdrawn still got installed | Wisp keeps looking, and throws a withdrawn installer away |
| Turning updates off did not stop a waiting one | It does. Choosing Update in the menu still works |
| Uninstalling could start the waiting installer | When an installer or uninstaller asks Wisp to quit, it only quits |
| An update turned the camera on for someone who had turned Wisp off | Wisp comes back turned off |
| A strange answer from the network could end the checks for good | The next check still comes |
| With administrator rights, the installer had them too | Wisp does not update itself then |

Still open: anyone who takes over the GitHub account can publish an update that every Wisp installs. Signing releases with a key that is not on GitHub would close that. It needs a decision from Yatin, because someone has to keep the key.

## D69. The setup and lessons wait for a hand and show results

Date: 2026-12-23. Decided by: Claude, after a design review.

- The setup starts counting when it sees a hand, not when the window opens. Before, someone who was still sitting down missed the first cues.
- It names the next finger before each cue, and countdowns round up, so they never show 0 while still running.
- In the wave lesson only the chosen hand counts.
- During a lesson the settings window says so, and the switch does nothing, because the lesson needs the camera.
- Resetting the settings keeps what describes the person or the computer: starting with Windows, updates, finger distances, and that the setup was done.

## D70. One error must not end anything for good

Date: 2026-12-23. Decided by: Claude, after a code review.

| Before | Now |
|---|---|
| One error in the window's timer froze the window, and Wisp could not be quit | Each step may fail on its own. The timer always goes on |
| One error in the tracker ended tracking without a word | A new tracker is started. After three failures in a row Wisp says so |
| One error while moving the mouse stopped control until a restart | Everything is let go, and control goes on. More than five errors in ten seconds still stop it |
| If Windows refused to release the button, for example during a UAC prompt, it stayed down | Wisp asks Windows whether the button is still down, and tries again every 0.1 seconds until it is up |
| Screens were read once, at the start | Read at the start of every move |
| Settings changed while the camera was opening were lost | They are applied once it is open |
| A hanging camera took up to 100 seconds to recover | It is opened again after 2 seconds without an answer, or 0.5 seconds of failed pictures |
| A camera was reopened by number, which can belong to another camera after unplugging | It is found by name |
| The camera stayed on while the computer was locked | Wisp lets go of it when the computer is locked, sleeps or switches to another person, and comes back if it was on |
| `Wisp.exe` showed errors to nobody | They are written to `%APPDATA%\Wisp\wisp.log` |

The log is at most two files of 200 KB. It holds errors, camera events and starts. It never holds hand positions, pictures or what the person does, and it is never sent anywhere.

A real mouse button that is held at the moment a Wisp drag ends is also released, because Windows cannot tell the two apart. That is rare, and a stuck button is worse.

## D71. The way back after a wave never counts

Date: 2026-12-23. Decided by: Claude, after Yatin reported wrong swipes. Changes D47.

In 152 seconds of normal use Wisp noticed six waves. Three went the opposite way 1.20 to 1.47 seconds after the one before. Two more strokes, just as clear, were missed. Four faults in the rules caused this:

| Fault | Fix |
|---|---|
| Moving the whole hand had none of the protection that flicking had, and only waited 1.2 seconds before the other way counted | One rule for both: 1.5 seconds |
| A movement back that was refused stayed in memory, and counted as soon as the time was over | It is used up |
| After a blurred gap the hand looked small, so its jump looked impossibly fast and the wave was dropped | Measured with the usual hand size |
| A hand that left the picture after a wave came back without a memory of it | The last wave is remembered for all hands |

Replaying the recording now gives six waves, both missed ones among them, and none that go the opposite way within 1.5 seconds. A sweeping movement in the setup recording, which nobody meant as waves, gives four instead of seven.

Considered:

- 1.0 seconds. Keeps a quick there and back on purpose, but also the hand coming back.
- 2.0 seconds. Fails two older tests that are based on real waves.
- Asking for a still hand first. Would lose nearly every wave Yatin makes.
- No waves for a second after a pinch. Would lose real ones too: they came 0.3 to 0.6 seconds after letting go.
- Turning waves off by default. Kept on for now. All evidence is from one person.

Not certain: whether Yatin meant the three opposite waves. If a quick there and back is wanted, 1.0 seconds is the number to try.

## D72. Clicks are checked in 3D

Date: 2026-12-23. Decided by: Claude, after Yatin reported wrong clicks and drags.

A review of all 60 pinches in 152 seconds of normal use found three wrong clicks, three wrong drags and three missed taps. Yatin has not confirmed these. They are judgements from the hand positions, for example a tap that was repeated half a second later because nothing had happened.

| Cause | Times | Fix |
|---|---|---|
| The gap bounced while the fingers closed. Wisp saw a tap, and then took the rest of the pinch for a drag | 2 clicks, 2 drags | The 3D gap must confirm an opening, or it must last 100 ms |
| A finger passed in front of the thumb without touching | 1 click | The 3D gap must have fallen |
| The tracker put the index fingertip on the middle one for single frames | 2 clicks, 1 drag, in the setup recording | Openings must last longer after such a jump |
| A tap lasted one frame, came right after a move, or started from fingers that rested nearly closed | 3 missed taps | Timed and measured more fairly |
| Moving away quickly after a click counts as selecting | 1 drag | None yet |

| | Before | Now |
|---|---|---|
| Clicks judged meant | 14 of 14 | 14 of 14, none later |
| Clicks judged wrong | 3 of 3 | 0 |
| Taps judged missed, now noticed | 0 of 3 | 3 of 3 |
| The same with noise, or at 15 and 20 FPS: wrong clicks | 0 to 3 | 0 |

Considered:

- Longer release times for everyone. 60 ms still let one of the bounces through, and 100 ms lost a real click and made most others later.
- Ignoring frames in which the index and middle fingertips are close together. Someone who holds them together could then never let go.
- For the last wrong drag: a shorter time for selecting, or asking for a still pinch first. Both break selections that Yatin made on purpose. It needs a recording with notes.

The limits come from one person. The one for bounces gives the same result from 0.06 to 0.14, and the one for passing fingers from 0.02 to 0.10.

## D73. Less delay between hand and pointer

Date: 2026-12-23. Decided by: Claude, after two reviews came to the same numbers.

| Change | Before | Now | Measured on |
|---|---|---|---|
| MediaPipe uses two processor threads | 19.6 ms a frame | 13.0 ms, for about 1% more CPU | A public photo at 1280x720 and 30 FPS, two runs each. Three threads: 17.6 ms |
| The filter notices faster that the hand has started (its speed limit 3 Hz, was 1), and trusts fast movement more (`beta` 40, was 20) | 25 ms behind | 11.7 ms | 31 recorded pointer moves |
| The same, distance between hand and pointer while moving | 0.031 hand sizes | 0.017 | The same |
| The same, shaking of a resting hand | 3.8 | 3.3 | The same, in thousandths of a hand size per frame |

`min_cutoff` went from 1.0 to 0.5, because with the old value a still hand moved the pointer by one more pixel. Steadiness in the settings still shows 100% for the normal value.

The old filter was so slow that it hid something else: hands often start back while the fingers still open. Now the pointer and the page ignore movement backwards during that moment.

Considered:

- Watching for only one hand while one has control. Would save about as much as the second thread, but switching costs a second copy of the model and a moment without tracking. Not needed now.
- Predicting where the hand will be. More than 20 ms overshoots at 30 FPS.
- Starting to move at once, and jumping back if it was a tap. The pointer would twitch at every click.
- A lower overlap limit in MediaPipe, so it finds fewer ghosts. It has only been tried on photos, and the larger hand already wins (D65).

## D74. Pointing with the index finger, as a choice

Date: 2026-12-23. Asked for by Yatin, who used another tool that points from the index finger and found it very accurate. Design by Claude.

The other tool is not known by name. The closest matches found are NonMouse, AirPoint and Cenno. No code was taken from any of them. The sources are in [RESEARCH.md](RESEARCH.md).

| Question | Choice | Why |
|---|---|---|
| Replace the pinch? | No, a setting. The pinch stays the normal way | Published tests disagree, and nobody has tried this one on Yatin's hand |
| Fixed place on the screen, or relative? | Fixed for as long as the finger points, then free to reposition | Fixed feels like pointing. Published tests found fewer errors when the hand can be moved back |
| One gain? | Less when slow, and the gap closes when fast | This way of pointing made 5.4% errors against 14.8% in a published test, and was faster |
| Which point? | The base of the finger, not the tip | A pinch moves the tip, and the click would miss. The tip can be chosen, to compare |
| What is the button? | Thumb and index pinch, and moving it drags at once | The pointer no longer needs the pinch, so no tap has to come first |
| Where does a click land? | Where the pointer was 150 ms before | In published tests most errors of bare-hand pinches came from the pinch itself |
| When does it follow? | Only when the other fingers are folded | Otherwise every hand in view would push the pointer around |

Both recordings give the same clicks, drags, scrolls and pointer movements as before in the normal way.

Not known yet: whether it is more accurate for Yatin, whether the pose tires the hand, and whether the pose is seen reliably from every side. A side by side comparison with a real hand comes next, and the numbers above are starting values until then.

## D75. The dot says what comes next

Date: 2026-12-23. Decided by: Claude, after a design review.

All five drags in Yatin's recording began as a pinch just after a click, and the dot gave no sign before any of them. A pinch held too long to click looked like one that would click. Nothing confirmed a click, and a desktop switched by mistake gave no reason.

The dot now has a white shape for what would happen next, and a ring for 0.15 seconds after a click. A label names the desktop switch. The shapes are in [GESTURES.md](GESTURES.md).

This explains mistakes, and does not prevent them: some of those drags began 0.07 seconds after the click, which is too soon to react to. A sound was considered and rejected, because it would be heard hundreds of times a day.

## D76. The window tells the truth, and people can say "that was wrong"

Date: 2026-12-23. Decided by: Claude, after a design review.

| Before | Now |
|---|---|
| With an unplugged camera, a dark room or stopped control, Home said "Wisp is on. Hold up a hand" | Home and the tray icon show the problem |
| A paused Wisp could only be turned off from the window | "Go on" is the main button |
| Nobody could say which clicks were wrong, so tuning depended on guesses | "That was wrong", in the tray menu and on Home, saves the last 20 seconds of hand positions with what Wisp did |
| Recordings stayed forever, with no way to delete them | Settings shows how many there are, and deletes them after a second press |
| The time for a click was fixed at 0.8 seconds | "Time for a click", 0.5 to 1.3 seconds |
| The label about administrator windows stayed on top of the work | It goes after 3 seconds |
| The tray icon was faint on a light taskbar, 2.2 to 1 | Darker colours there |
| No starting with Windows, no version, no F-key alone as the hotkey | Added. Starting with Windows is off until someone turns it on |

"That was wrong" keeps the last 20 seconds in memory while Wisp is on, and writes them only when asked. The file has hand positions, what Wisp did, and the settings without the camera's name and the hotkey. It is never sent. A list of recent actions with a button for each was considered and left out: twenty seconds hold them all.

Left for later: lessons drawn in the style of the window, screen reader support (tkinter offers none), and undoing a single setting.

## D77. A failed update keeps the old version

Date: 2026-12-23. Decided by: Claude, after a security review. Corrects D60, which said this was already so.

The installer deleted the old version before it unpacked the new one. A full disk, a virus scanner or a power cut in between would have left no Wisp at all. And when a file was in use, the update stopped but nothing started Wisp again.

Now everything is unpacked next to the old version first. Then the two folders are swapped, and the old one is deleted last. After any failure the old version starts again, and stays off if it was off. Nothing is replaced while Wisp or a lesson still runs: Windows does not prevent that by itself, as D60 assumed. No update installs while the computer is locked, because Wisp is only off for that time. `packaging/test_installer.ps1` tries all of this with a stand-in for Wisp.

The build also stops if the installed packages differ from `uv.lock`.

Considered and left as they are:

- `WISP_UPDATES` still works in the released app, only for this computer. A program that can set it can already do anything the user can.
- After a hard crash during a drag the button can stay down until the next click. Wisp cannot tell at its next start whether the button is really held.

Open, because it needs Yatin: signing updates with a key of our own. Today anyone who gets into the GitHub account can send a program to every Wisp.
