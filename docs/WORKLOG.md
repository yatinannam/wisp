# Work log

Newest first. Add an entry for every working session, in the same commit as the work. Say what changed, what was checked, and what comes next. Record failures too.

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
