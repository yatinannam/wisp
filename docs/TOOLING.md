# Tooling

## Graphify (knowledge graph)

[Graphify](https://graphify.com/) turns the repo into a graph, so questions about the code can be answered without reading every file. It is free, Apache-2.0, needs no account, and parses code on this machine.

The PyPI package is `graphifyy`, with a double y. The command is `graphify`. `graphify-cli` on PyPI is a different project.

### Set up on a new machine

```
uv tool install graphifyy
graphify hook install
graphify update .
```

The Claude Code skill and hooks are already committed in `.claude/`. `graphify hook install` adds local git hooks that refresh the graph after commits, checkouts, merges and rebases. Git hooks are not shared through the repo, so run it once per clone.

### Everyday commands

| Command | Use |
|---|---|
| `graphify update .` | Refresh the graph by hand. The git hooks normally do this. |
| `graphify query "how does drag start"` | Broad question across files |
| `graphify def NAME` | Where something is defined |
| `graphify callers NAME` | What calls it |
| `graphify section "Safety rules"` | Print one section of a doc |

### See the graph

```
start graphify-out\graph.html
```

This opens an interactive map in the browser. It is a local file, with no account or website involved. The page loads its drawing library from unpkg.com, so it needs an internet connection to draw. If the file is missing, run `graphify update .` first.

`graphify-out/GRAPH_REPORT.md` is a text summary that can be read in any editor.

### What it stores

Everything is in `graphify-out/`. It is not committed, because it can be rebuilt in seconds and changes after every commit (D18).

## Python environment

Because the repo is inside OneDrive, the environment lives outside it. Run the first line in every new PowerShell window, or set it once in Windows.

```
$env:UV_PROJECT_ENVIRONMENT = "$env:LOCALAPPDATA\wisp\venv"
uv sync
```

## Running Wisp from source

| Command | What it does |
|---|---|
| `uv run python -m wisp` | Starts the app: window, tray icon, hotkey and the dot by the pointer. `--hidden` starts it without the window. |
| `uv run python -m wisp --doctor` | Checks the camera, the light, the speed and the settings, and says what to do about problems |
| `uv run python packaging/make_icon.py` | Writes `wisp/wisp.ico` again, after a change to the icon |
| `uv run python tools/targets.py finger` | A page of targets to click while Wisp is on. Writes the time and the wrong clicks to `%LOCALAPPDATA%\wisp\targets`. The name (`pinch`, `finger`, `mouse`) only labels the round, `--results` compares them. |
| `uv run python -m wisp --debug` | Opens the camera window with the hand and numbers drawn on it. Esc, Q or the close button ends it. |
| `uv run python -m wisp --debug --control` | Same window, and your hand works the real mouse |
| `uv run python -m wisp --setup` | The guided setup of about a minute: spot, pinches and reach. Saves hand positions as `recordings/setup.json`. |
| `uv run python -m wisp --teach` | A guided session of about 90 seconds that teaches Wisp your pinches. Repeat it to train further, because each session builds on the last ones. Saves `hand_model.npz` and `hand_samples.npz` in `%APPDATA%\Wisp`. They hold hand positions, never pictures. Delete `hand_model.npz` to undo it. |
| `uv run python -m wisp --teach-waves` | A guided session of about 70 seconds that fits the desktop wave to you, for both hands and both directions. Saves hand positions as `recordings/waves.json`. |
| `uv run python -m wisp --debug --record taps` | Same window, and saves hand positions to `%APPDATA%\Wisp\recordings\taps.json`. Numbers only, never pictures. |
| `uv run python -m wisp --measure 10` | Prints speed, delay and CPU use after 10 seconds. No window. |
| `uv run python -m wisp --list-cameras` | Prints camera names |
| `uv run pytest` | Runs the tests. They need no camera. |

Add `--camera "part of the name"` to use a specific camera, and `--hand left` or `--hand right` to use only that hand.

Click the debug window, then tune the feel with these keys. Changes are saved when the window closes, in `%APPDATA%\Wisp\settings.toml`.

| Key | Changes |
|---|---|
| `+` `-` | Pointer speed |
| `]` `[` | Steadier, or quicker to respond |
| `.` `,` | Allow longer or shorter taps |
| `g` | Glide on or off |
| `k` | Follow the pinch or the palm |
| `p` | Pause or resume |
| `0` and `9` | Scroll faster or slower |
| `r` | Back to the defaults |

## Building the package

```
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

The app goes to `%LOCALAPPDATA%\wisp\dist\wisp`, with a zip beside it. The script prints both sizes.
