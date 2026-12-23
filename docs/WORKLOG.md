# Work log

Newest first. Add an entry for every working session, in the same commit as the work. Say what changed, what was checked, and what comes next. Record failures too.

## 2026-12-23: Tuning round, part 2

Yatin's verdict on part 1: it felt fine, but there are still wrong clicks, drags and swipes, and another tool that points from the index finger felt far more accurate. Seven reviews ran side by side: security, design, code, clicks and drags, swipes, tracking, and index finger pointing.

Fixed so far:

- MediaPipe's usage statistics are blocked (D67).
- The updater is stricter, and an update no longer turns the camera on (D68).
- The setup and lessons wait for a hand, name the next finger and show their results (D69).
- One error no longer freezes the window, tracking or control, and the mouse button cannot stay down (D70).
- Swipes: the hand coming back no longer switches desktops, and two missed kinds of wave count (D71).
- Clicks and drags: the wrong clicks and two of the three wrong drags in the recording are gone, and three missed taps count (D72).
- About 20 ms less delay between hand and pointer (D73).
- New: pointing with the index finger, as a choice in Settings (D74).
- The dot shows what a pinch would do next, confirms clicks, and names desktop switches (D75).
- Home shows problems and "Go on", "That was wrong" keeps the last 20 seconds, and more settings (D76).
- A failed update keeps the old version and starts it again (D77).
- `tools/targets.py`, a page of targets that measures time and wrong clicks, to compare ways of pointing.

Checked:

- All 881 automated tests pass. New rules were also run against the old code, to see their tests fail there.
- The normal way of pointing gives the same clicks, drags, scrolls and movements in both recordings, before and after the new mode.
- `packaging/test_installer.ps1`: 16 checks, among them a file in use, a running lesson and a failure while unpacking.
- The packaged 0.3.0 tracked for three minutes and opened no network connection. The usage statistics would have gone out after one.
- Measured on the packaged app with the camera: 30.5 FPS, 4 to 7% CPU, 27 ms from picture to result in the middle and 53 ms at worst (95%). Hardly any hand was in view, so the delay with a hand is still to be measured.
- The settings window, light and dark, at two sizes, with a stand-in engine.

Not tested:

- Everything new with a real hand: pointing with the finger above all, but also the new rules for clicks and waves.
- An update from the real GitHub page, and starting with Windows in the installed app.
- The camera letting go when the computer is locked or sleeps.

Went wrong:

- A review of the new code found twelve mistakes before anyone used it. The worst: after a pointing hand left the picture, Wisp did not react to any hand until it was turned off and on. My tests had only lost the hand for two pictures.
- One commit went in with a failing test and was corrected right after.
- `uv.lock` still had the version from before 0.1.0. The packages were right.

Then Yatin asked to publish it, so that the installed 0.2.0 can update itself, and 0.3.0 went out on GitHub before a real hand had tried the new rules. The notes say so.

Checked for the release: the real app installed from a real installer under a test name, every file the same as the built one, and removed again. The updater of 0.2.0 finds 0.3.0 on GitHub, and the download has the right SHA-256.

Went wrong: a download was tried before the release existed. GitHub remembered that answer, and kept saying "not found" to plain requests for a while. Wisp and browsers were not affected. Next time, ask for the file only after publishing.

Next: see whether the installed 0.2.0 updates itself, which nobody has seen happen from the real page yet. Yatin tries both ways of pointing, with the target page, and says which clicks in the old recording were meant. Waiting for Yatin's decision: signed updates with our own key.

## 2026-12-23: The README was wrong about telemetry

A security review found that MediaPipe 1.5.0 sends usage statistics to Google: 127 to 190 bytes, 60 seconds after tracking starts and every 60 seconds after that. They hold versions, times and speed, but no pictures and no hand positions. MediaPipe's own package description says so, and makes the developer responsible for consent. The README said "no telemetry" and that the update check was the only network access.

Checked: the logging client and Windows' HTTP library are in the MediaPipe file that Wisp ships. The review saw the attempts with sending blocked.

Went wrong earlier: the check that the app makes no network connection only ran for 8 seconds, and the first message goes out after 60.

Changed: the README tells the truth. Next: block the sending inside Wisp.

## 2026-12-22: Tuning round, part 1

Yatin installed 0.2.0, and it works. Then came the guided setup and the finger lesson with a real hand, and 2.5 minutes of normal use while Wisp recorded hand positions.

Fixed:

- Clicks nobody made, when the tracker saw a small ghost on the real hand (D65).
- The setup counted held pinches as missed, and set the speed too high after a sweep with an open hand (D66).
- The setup counted as done when no hand was seen.
- The finger lesson said "not clear enough" when Wisp already told the fingers apart 99% of the time.

Checked:

- The same recordings through the old and the new code. Setup: 2 of 8 pinches before, 6 of 8 now, and speed 1.55 before, 0.70 now. Seven clicks caused by the ghost before, none now.
- The recording ran at 30.0 FPS. CPU and delay were not measured.
- All 732 automated tests pass.

Not tested: the changed setup with a real hand.

Open: in the setup recording the index finger bounced three times in 0.4 seconds while closing once, which gave two clicks. Not yet known whether that was the finger or the tracker. The recording of normal use has no notes on what went wrong, so it cannot say yet which clicks were meant.

Next: Yatin's notes on that recording, a longer one, then the rest of the tuning and 0.3.0.

## 2026-12-21: Launch film

Asked for by Yatin: a short, cinematic launch film for LinkedIn and GitHub, with and without narration.

Made: a 24.9-second film at 1920x1080 and 60 FPS, in two versions, one with narration. It was built with HyperFrames from an HTML composition. The composition, the sound generator and the films are outside the repository, in `%LOCALAPPDATA%\wisp\brag-output`. Nothing in the app changed.

- The hand is drawn live from the same 21 landmarks that Wisp tracks, so the landmark scene matches it exactly. No camera footage was recorded or used.
- The Wisp window in the film is the real one, captured with a fake engine: no camera, and no input sent.
- The shapes and colours of the pointer dot are copied from `wisp/pictures.py`.
- The music and sound effects were synthesised for the film. The narration uses the Kokoro voice model, run on this computer.
- The numbers shown are the README's: 30 FPS, 20 to 25 ms, 5 to 8% CPU, on the Intel Core Ultra 5 225U laptop.

Checked: `hyperframes check` passes with no findings. Both versions are 24.9 s at 60 FPS and -14 LUFS, with the title frame as the first frame for thumbnails.

Not done: the sound was only measured (loudness, spectrum), not listened to.

Then the version with narration went at the top of the README. GitHub only plays a video there if it was uploaded on its website, and only up to 10 MB, so a 9.7 MB copy at the same size and frame rate was made for it, and Yatin uploaded it.

Next: Yatin posts the film on LinkedIn.

## 2026-12-21: Updates, the dot, and the README

Asked for by Yatin: Wisp should update itself from GitHub, like Island. A design agent should check the pointer dot and its spacing. The README should be professional and technical. The newest version should be on the releases page.

Added: updates (D63) and a new dot (D64). `--doctor` also says whether a newer version exists. The README was rewritten.

Checked:

- The real update path, with a pretend GitHub on this computer: the installed app found a newer version, downloaded and checked it, and its installer replaced the running Wisp and started it again in the tray. Nothing was left behind.
- `--doctor` reached the real GitHub.
- All 725 automated tests pass. The app ran with the new dot at 6% CPU.

Not tested: an update from the real GitHub page, which needs a release newer than the installed one.

## 2026-12-21: M6, setup

Yatin tried the release on this computer: installed it, used it, and uninstalled it with the choice to delete Wisp's data. That also deleted all recordings and the finger training. Wisp had not said that recordings were part of it, so the question now names them.

Added: `--setup`, a guided setup of about a minute, offered on Home until it has been done. Plan: [M6](plans/M6-setup.md). Decision D62.

Checked:

- Simulated people: one like Yatin keeps the defaults, a loose pincher gets a looser pinch limit and all 8 taps noticed, a short or long reach changes the speed within 0.5 to 2, and too near, too far and too dark each get advice.
- Doing nothing, or stopping early, changes nothing. With the camera, the setup window opened, and stopping it saved nothing.
- All 644 automated tests pass.

Not tested: with a real hand. The reach of 2 hand sizes that gives the default speed is an estimate.

Next: Yatin runs the setup and the finger lesson, and a new recording. Then the tuning round.

## 2026-12-20: New window, hand setting and first download

Feedback from Yatin: likes the app and the dot, and can work the window by hand. The settings should look more refined. With only the right hand chosen, the left one still worked. Put the app on GitHub so that a friend can test it.

Fixed:

- The choice of hand was only checked when a hand appeared. A hand already in view kept working, and could even hold the button down in the middle of a drag. The other hand is now dropped after 250 ms.
- Turning off "pause with a fist" during a pause left Wisp paused.

Added: a new window (D61), a setting for the hotkey, an installer (D60), [RELEASING.md](RELEASING.md), and a README for new users.

Checked:

- Every setting in the window has a test. Most change it while a hand is working.
- In the wave session, which names the hand for every moment, the left and right labels were wrong in 1 of 1840 frames. With one hand chosen, the other got through in none.
- All 628 automated tests pass.
- The installer was installed, updated over a running Wisp, and uninstalled again. Nothing was left behind, and the personal settings stayed.
- The installed app made no network connection in 8 seconds of tracking.

Went wrong: the first version of the installer would have emptied whatever folder it was pointed at. It now only ever uses its own.

Not tested: a computer without developer tools, Windows 10, several screens, and the new window with a real hand.

Next: what the first tester says. Then M6, calibration.

## 2026-12-20: M5, the app

Feedback from Yatin: no more wrong left clicks, and the distance is fine for now. Everything should be optimized and debugged once more towards the end. Wisp should be released on GitHub like Island, so anyone can use it. See D59.

Added: `python -m wisp` is now an app. Plan: [M5](plans/M5-app-shell.md). Decisions D55 to D58.

- Tray icon with a menu, and the hotkey Ctrl+Alt+H.
- A window with an on and off switch, settings, all gestures, and the lessons.
- A dot by the pointer that shows the state, with short messages such as "Open your hand to pause".
- The camera picture is hidden. A small window shows it when asked.
- A note when an administrator window blocks Wisp.
- `--doctor`.

Measured with the webcam, no hand in view:

| | CPU, whole processor |
|---|---|
| Tracking, in the tray | 5.7% |
| With the camera picture open | 5.2% |
| Turned off | 0.2% |

Checked:

- All 560 automated tests pass.
- In a live run, the app turned on by itself, the hotkey closed the camera and opened it again in 0.3 seconds, pausing showed on the icon, a second start found the first, and quitting left nothing running.
- Wisp's window was looked at in light and dark mode.
- The packaged app is 91 MB zipped. Its tray icon, dot, window, hotkey and `--doctor` work. It uses 222 MB of memory.
- The ninth recording is the first with the finger fix and new finger training. All 12 left clicks in it were clearly the index finger, with the hand further away than ever, at 0.137 frame heights.

Went wrong: one test read the real settings folder after a change. It changed nothing, and now uses a temporary one.

Known problem: if Wisp is ended by force, Windows keeps its longer double-click time of 800 ms until the next sign-out.

Not tested: the dot and the window with a real hand, the lessons started from the window, display scaling other than this laptop's, several screens, and the note about administrator windows with a real one.

Next: try it by hand. Then M6, calibration.

## 2026-12-20: Middle finger clicks and distant hands

Feedback from Yatin: selecting is nice and can still be optimized. Pinching with the middle finger to scroll sometimes left-clicks. Wisp is less smooth from further away.

Found in the eighth recording: three middle finger pinches that clicked, and a hand 13 to 25% smaller than in most earlier recordings. The finger model was taught with the hand much closer, at 0.275 frame heights and not 0.187.

Changed: decisions D53 and D54.

Checked on all nine recordings, old against new:

- The three wrong left clicks are now right-clicks. All 24 taps with known answers are still right.
- 19 more taps count as clicks, because the steadier point no longer makes them look like movement. At least two came right before selecting text, so they were meant. The rest is not known.
- One click is gone. It came just before the hand jumped across the picture.
- Waves and pauses are the same.
- The pointer shakes 5 to 15% less in slow movement, on the old 640x480 recordings. The sharper picture comes on top.
- The window runs at 30 FPS with 20 ms delay and 6.4% CPU at 1280x720.

All 474 automated tests pass.

Went wrong: the first picture tests compared two different hands, because the test photo shows two. They were repeated.

Not tested: with a real hand.

Next: teach again from the normal seat, then M5.

## 2026-12-20: Tap and move to select

Feedback from Yatin: scrolling is nice now. Nothing happens by accident any more. Selecting part of a text is hard and confusing. All controls should be optimized again towards the end.

Changed: decision D52.

Checked:

- All 466 automated tests pass.
- All eight recordings keep every click, right-click, wave and pause. All ten attempts to select in the seventh recording would now select.
- In Edge, simulated hands selected "alpha bravo charli" and " golf hot", so letter by letter. Two taps still select a word, and moving the pointer later selects nothing.

Went wrong: a scratch script named `select.py` was loaded by Python in place of its own module of that name. It opened Edge and sent clicks and drags outside the test, three times, near the top left of the screen. Windows Terminal was there when checked afterwards. It also left a browser profile in `%APPDATA%\Wisp`, which is removed. The first comparison of recordings failed for the same reason and was repeated.

Not tested: with a real hand.

Next: M5, the app shell.

## 2026-12-20: Grab the page to scroll

Feedback from Yatin: waves work with both hands. Two-finger scrolling is rough, goes too little or too far, and starts by accident a lot.

Found and changed: decision D51. Two-finger scrolling is gone. Thumb and middle finger now grab and throw the page, and holding still first drags. The keys 9 and 0 change the scrolling speed.

Checked:

- All 446 automated tests pass.
- All seven recordings give the same clicks, waves and pauses as before. Two things differ: one right-click tap now catches a gliding page, and one extra wave and one extra click appear where a drag used to be.
- Simulated hands scrolled a page in Edge. In a slow stroke it moved in every screen frame, 17 ms apart, by at most 10 pixels and never the wrong way. One hand size moved it 493 pixels slowly, and 1949 quickly, of which 1512 was the glide.

Failed first: the page could glide against the stroke, because hands start back before the fingers open.

Wisp paused once in the recording, at 31 seconds, and resumed 5 seconds later. Whether that was meant is not known.

Not tested: with a real hand.

Next: try it by hand, then M5.

## 2026-12-20: M4, scroll and pause

Yatin agreed to go on with M4, and wants waves improved further later.

Added: two-finger scrolling, pausing with a fist, the `p` key in the window, and resting when no hand is visible. Decisions D48 to D50. Plan: [M4](plans/M4-scroll-pause.md).

Measured with the webcam, with no hand in view:

| | Full speed | Resting |
|---|---|---|
| Looks for a hand | 30 a second | 4.5 a second |
| CPU, whole processor | 3.5% | 1.0% |
| Delay, median | 18 ms | 23 ms |

Checked:

- All 440 automated tests pass.
- All six recordings give the same clicks, drags and waves as before, and no pauses.
- One recording has two fingers up three times, for 0.7 to 1.8 seconds, from before scrolling existed. Wisp would now scroll there.
- Simulated hands scrolled a real window up and down. Pausing and resuming worked, and nothing got through in between.
- The debug window runs at 30 FPS with 16 ms delay.

Failed first: a fist that paused right away was set off by a resting hand. A first version of the fist rule also lost one real click to a single misread frame.

Not tested: scrolling and pausing with a real hand. Sideways scrolling in a real program.

Next: try it by hand, then M5, the app shell.

## 2026-12-20: Waves are wrist flicks

Feedback from Yatin: waves are better, but still need work. Yatin did the guided wave session.

Found: Wisp noticed 0 of those 20 waves. Yatin flicks the wrist, and Wisp only watched the palm. So the 17 waves in the entry below, from a recording without labels, said little about how well waves work.

Changed: decision D47. `--teach-waves` now fits the flick, and accepts waves that start up to 0.8 seconds late.

Checked:

- Replaying the session finds 4 of 5 waves for each hand in each direction. Three more were noticed outside the cues, each in the direction asked for in that part.
- No false waves in 950 seconds of normal use.
- All 396 automated tests pass.

Not tested: live, with a real hand.

## 2026-12-20: Waves with either hand, both ways

Feedback from Yatin: the resting hand is good enough now. Waves are not accurate. Each hand should be able to go both ways. No accidental waves. Yatin offered to be recorded.

Found in the fifth recording: the hand blurs out of sight in the middle of nearly every fast wave, and often comes back labelled as the other hand. Wisp dropped the wave and then reacted to the hand coming back, which switched the wrong way.

Changed: decisions D45 and D46.

| What | Before | Now |
|---|---|---|
| Waves noticed in the fifth recording | 8 | 17 |
| False waves in 950 seconds of normal use | 0 | 0 |

Checked:

- 370 automated tests pass, with waves copied from the recording.
- Simulated waves with each hand in each direction, including a gap and a changed label, switched the real desktops correctly.

Not tested: `--teach-waves` with a real hand.

Next: confirm by hand, then M4, scrolling and pause.

## 2026-12-20: Resting hand, waves and more training

Feedback from Yatin: teaching helped, but could go further. With the hand resting, up and down movement is inaccurate. A wave could switch desktops.

Result of Yatin's first `--teach` session, on the lessons kept for testing: the model is right on 99.2% of frames, distance alone on 92.5%. This is the first result with a real hand.

Changed: decisions D42 to D44.

Measured on the four recordings:

| What | Before | Now |
|---|---|---|
| Pointer travel with a resting wrist, up and down, per third of a second | 0.016 screen heights | 0.151 |
| Such moments where the pointer hardly moves | 30% | 7% |
| Shake while holding still | 6.0 pixels | 5.0 pixels |
| Unevenness of pointer steps | 0.73 | 0.78 |
| Labelled taps found | all 24 | all 24 |
| Waves noticed in normal use | | 0 |

Checked:

- 346 automated tests pass.
- Simulated waves switched the real desktop in both directions. No key was left down.
- Real clicks in a test window: six different actions arrived correctly, and five more clicks left the pointer exactly in place.

Problems:

- The pinch point shifts as the fingers open, which first dragged the pointer away at every release. Wisp now switches to the palm at that moment.
- The new file was first called `wave.py`, the name of one of Python's own modules. That could have broken the packaged app. It was renamed, and a test now prevents this.

Not tested: waves and the resting wrist with a real hand.

Next: confirm by hand, then M4, scrolling and pause.

## 2026-12-19: Telling the fingers apart at any angle

Feedback from Yatin: much better, but the middle finger sometimes moves the pointer, depending on the angle of the hand, and right-clicks are unreliable. Suggested using existing trained models and training from there.

Found in the third recording: one frame with the wrong finger closer was enough to switch. At least 8 clear middle finger pinches were treated as index pinches.

Changed:

- The finger is judged over the whole pinch and then locked (D40).
- Looked for existing models and data, and tested the best one (see `RESEARCH.md`).
- Added `--teach`, which trains a small model on the person's own hand (D41).
- Recordings now include MediaPipe's 3D points.

Checked:

- 320 automated tests pass.
- The labelled taps in the first recording are still all found: 10 of 10, 10 of 10 and 4 of 4.
- In the third recording, 4 of 100 pinches still go against the evidence of the whole pinch. All 4 are close to even.
- Real Windows input in a test window still gives the right events.

The privacy test that forbids saving arrays was narrowed. Two files may now save hand positions, and new tests check that nothing the size of a picture fits in them.

Not tested: `--teach` with a real hand. Until then, the improvement from training is only shown on computer-made hands.

Next: run `--teach`, then M4, scrolling and pause.

## 2026-12-19: Instant clicks and continuous tapping

Feedback from Yatin: better, but after a single tap the hand has to open and reset before a double tap works. Turning the hand disturbs the pointer sometimes. Open to different gestures.

Found in both recordings: during quick taps the fingers rest only about 0.30 apart and close to about 0.13. Wisp used fixed limits and never saw the hand as open.

Changed: decisions D36 to D39. Clicks are sent at release, dragging uses the middle finger, and open and closed are judged by change.

Results:

| What | Before | Now |
|---|---|---|
| Time from release to click | about 250 ms | under 50 ms after the fingers open |
| Taps found in the second recording | 28 | 44 |
| Clicks from the 5 labelled double taps | 10 as double-clicks | 10 |

Checked with real Windows input in test windows:

- A click, then a sudden double tap, with the fingers never opening past 0.3: three clicks, and the word was selected.
- Six quick taps: exactly six clicks.
- Two clicks 650 ms apart count as a double-click while Wisp has control. At 900 ms they do not. The limit went back to 500 ms afterwards.
- A middle finger drag selected single letters.

292 automated tests pass.

Not tested: middle finger drags with a real hand. Neither recording contains one.

Note: Yatin's saved settings have glide turned off, so the pointer moves 30 times a second there, not 64.

Next: confirm by hand, then M4, scrolling and pause.

## 2026-12-19: Tuning from a real hand

Feedback from Yatin: movement is better, but turning the hand sometimes disturbs it. Double tap and drag is often missed. The camera picture freezes while dragging Wisp's window. Clicks feel slow. Yatin allowed the recording to be read.

Found in the recording (224 seconds, 6706 frames):

| Problem | Cause |
|---|---|
| Taps missed | Natural taps take about half a second. The limit was 0.2. |
| Drags missed | The first tap was too slow to count, or the fingers opened too little between the two pinches |
| Drags dropped | A loose pinch wobbles open for one or two frames |
| Uneven pointer | Pictures arrive in clumps, which looked like sudden hand speed |
| Frozen picture | Windows stops a window from drawing while its title bar is held |
| Short dropouts | The hand went missing for up to 450 ms, and only 150 was allowed |

Changed: decisions D30 to D35, and all tap tests rewritten around the recorded finger gaps.

Results:

| What | Before | Now |
|---|---|---|
| Single taps found | 0 of 10 | 10 of 10 |
| Double taps found | 0 of 5 | 5 of 5 |
| Right-click taps found | 0 of 4 | 4 of 4 |
| Unevenness of pointer steps in the replay | 1.18 | 0.79 |
| Frame spacing error, live camera | 18 ms | 3 ms |
| Redraws while the title bar is held for 0.6 s | 0 | 19 |

Checked: 277 automated tests pass. With half-second taps and real Windows input, the test window received exactly one click, one double-click, one right-click and one clean drag.

Corrections: the first look at the recording suggested 22 FPS. The real average was 30, arriving in clumps. The measured tracking delay is now 26 ms, up from 12, because it includes time that frames spent waiting to arrive. That time was always there.

Not tested: the new rules with a new recording. They were tuned and checked on the same one.

Next: confirm by hand, then M4, scrolling and pause.

## 2026-12-19: M3 clicks and drags

Changed:

- Added click, double-click, right-click and drag.
- Added checks against accidental clicks (D27) and stuck buttons (D28).
- Added a recorder for hand positions (D29), and keys to tune the tap time.
- Swapped mouse buttons in Windows are respected.

Checked on the target laptop, with a simulated hand and real Windows input in a test window:

| Action | What the window received |
|---|---|
| Tap | One press and release, 263 ms apart. Pointer did not move. |
| Double tap | A real double-click, which selected a whole word. Presses 269 ms apart, against a limit of 500 ms. |
| Middle finger tap | One right-click |
| Tap, then pinch and move | One press and release. Selected single letters, so Windows saw a clean drag and not a double-click. |
| Pinch and move | No button events |

234 automated tests pass, most gesture tests at both 15 and 30 FPS.

On public test photos, curled fingers measured 0.57 to 0.68 and straight ones 1.33 to 1.37. The limit is 0.85.

Not tested:

- A real hand. Whether 200 ms is long enough for a natural tap, and whether a real middle finger pinch counts as uncurled, are the main open questions.
- How the 250 ms click delay feels (D2).

Next: tune with a real hand, then M4, scrolling and pause.

## 2026-12-19: M2 fixes after the first real try

Feedback from Yatin: pleasant to use, small targets are reachable after tuning, and no missed or false pinches. Sideways movement was mirrored, either hand should work, waiting for "ready" is annoying, and it takes too much arm movement.

Changed:

- Fixed the mirrored pointer. The camera faces the person, so its picture is the other way round. The debug window flipped it, but the pointer code did not.
- Either hand now works (D23).
- No noticeable wait before a pinch (D24).
- Less arm movement needed (D25).
- Tuned settings are saved (D26).

Measured:

| What | Result |
|---|---|
| Tracking with no hand, one hand, two hands | 10, 17 and 16 ms |
| CPU in the same cases | 2.9%, 4.2% and 4.1% |

Checked: 146 automated tests pass.

Why the tests missed the mirroring: the made-up hands used the same wrong direction as the code. They now produce a camera's view of the hand, and one test checks that moving right moves the pointer right.

Not tested: the new speed, the quicker start and switching hands, with a real hand.

Next: M3, clicks and drags.

## 2026-12-19: M2 cursor

Changed:

- Pinching and moving the hand now moves the real pointer. Letting go freezes it.
- Added smoothing, acceleration, screen edges, undo of small slips on release, and gliding between camera frames.
- Added live tuning keys to the debug window.
- Decisions D19 to D22.

Feedback from Yatin on M1: the left and right labels are correct, and the window ran smoothly. The frame rate in a dim room was not read, so that is still unmeasured.

Measured on the target laptop:

| What | Result |
|---|---|
| Control work per frame | 0.35 ms |
| Pointer steps | 64 per second |
| Real camera with the debug window | 29 FPS, 10 ms median, 18 ms p95, 3.9% CPU |
| Smoothing delay, simulated | 11 ms fast, 34 ms slow |
| Shake with a still hand, simulated noise | under 2 pixels |

Checked:

- 128 automated tests pass. They use made-up hands at 15 and 30 FPS.
- The real pointer lands on the exact pixel, including all four corners.

Problems:

- The pointer first stopped 2 pixels short of the screen edges. Fixed.
- One early check missed the exact pixel 5 times out of 8. It never happened again in more than 280 moves, so the touchpad was probably touched during that run.
- A fist counted as a pinch (D22).

Not tested:

- A real hand moving the real pointer. How it feels is the main open question.
- The noise level of this camera. The simulated level is a guess.
- More than one screen, except in simulation.

Next: tune by feel, then M3, clicks and drags.

## 2026-12-19: M1 tracking

Changed:

- Added camera reading, hand tracking, the debug window and the first commands.
- Added the trial package build.
- Blocked the Windows background slowdown (D13).
- Corrected the M0 speed figures, which were measured while Windows was slowing the test down.
- Confirmed D11 and D12, and updated the gesture spec for a briefly lost hand.

Measured on the target laptop:

| What | Result | Target |
|---|---|---|
| Camera, real, 640x480 | 30 FPS | 30 FPS |
| Tracking, real camera | 30 FPS | 30 FPS |
| Frame arrival to result, real camera | 9 ms median, 18 ms p95 | part of 60 ms |
| CPU, real camera | 3.0% | under 15% |
| Package | 232 MB on disk, 88 MB zipped | under 120 MB download |
| Package, real camera | 30 FPS, 18 ms median, 4.3% CPU | |

Checked:

- 54 automated tests pass. They cover camera loss and reconnect, a busy camera, choosing the real camera over a virtual one, dropped frames, and clean shutdown.
- Other tests check the project rules: no emojis, no saved frames, no pictures in the repo.
- The landmarks line up with the hand on MediaPipe's public test photo. The photo is not in the repo.
- The real window opens, and its close button ends the program.

Problems:

- Speeds jumped between 10 ms and 70 ms for the same work. The cause was the Windows background slowdown.
- Graphify rewrote its committed files after every commit, which blocked switching branches. The graph is no longer committed (D18).
- MediaPipe cannot open its model from a folder with non-English letters in the name. Wisp loads the file itself to avoid this.

Not tested:

- The delay inside the camera itself.
- Unplugging the real camera, or another app taking it. Only simulated.
- A dim room. The room was bright during every test.
- Whether MediaPipe's left and right labels match the real hand. M2 needs this.
- The package on a computer without Python.

Next: M2, moving the cursor with a pinch.

## 2026-12-19: M0 research

Changed:

- Finished `RESEARCH.md`: measurements, answers to all seven questions, project comparison and the features table.
- Marked the design as approved (D10).
- Proposed how to handle the tracking library (D11) and a briefly lost hand (D12).
- Added how to view the knowledge graph locally to `TOOLING.md`.

Checked:

- Read source code from ten projects and the README of one more, plus three papers and guidance from Apple, Meta, Microsoft and libinput.
- Measured hand tracking speed, CPU use, mouse input delay and package size on the target laptop.

Problems:

- The first tracking benchmark stretched the test image and missed the hand at 1280x720. Fixed by padding the image, then rerun.
- The 640x360 speed changed between runs, so that figure is not reliable.
- The Microsoft Store pages could not be read directly, so there are no user reviews.

Not done:

- No camera was opened, so camera delay and low-light frame rate are unknown.
- No competitor was run.

Next: review the features table, D11 and D12. Then M1.

## 2026-12-19: Brief review and project setup

Changed:

- Saved the original brief word for word in `BRIEF.md`.
- Wrote the v1 design, gesture specification and decision log.
- Changed how a drag starts: tap, then pinch again and hold (D1, D2).
- Installed Graphify and connected it to Claude Code and git.
- Created the GitHub repository.

Checked:

- Package versions, sizes, licences and dependencies on PyPI.
- Licence and activity of the main competing projects.
- The target laptop's CPU, cameras and display.
- Graphify in a throwaway folder first, to see which files it writes.

Not done:

- No application code exists, so there are no FPS, CPU or latency numbers.
- The M0 research is only started. No competitor source code has been read.

Next: approve `DESIGN.md`, then do the full M0 research and stop at the "Features to adopt" table.
