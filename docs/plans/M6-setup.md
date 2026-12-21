# M6 Setup

**Goal:** a guided setup of about a minute that fits Wisp to a new person and their room. It replaces the calibration wizard of the brief.

**Spec:** [BRIEF.md](../BRIEF.md) section 7, item 7, and decision D62.

## Parts

- [x] `wisp/setup_session.py`: three steps, then the new settings. Pure logic, driven by tracking results.
- [x] `wisp --setup` runs it in the lesson window and saves hand positions as `recordings/setup.json`.
- [x] The window offers it on Home until it has been done once.

## Review focus

1. Doing nothing, or stopping early, must change nothing.
2. A hand that is too near or too far, or a dark room, must get advice, and the setup must not wait for ever.
3. A loose pinch must be noticed after the setup, and a tight one must keep the default limit.
4. A pointer speed from the sweep must stay between 0.5 and 2.
