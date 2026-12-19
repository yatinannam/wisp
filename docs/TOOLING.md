# Tooling

## Graphify (knowledge graph)

[Graphify](https://graphify.com/) turns the repo into a graph, so questions about the code can be answered without reading every file. It is free, Apache-2.0, needs no account, and parses code on this machine.

The PyPI package is `graphifyy`, with a double y. The command is `graphify`. `graphify-cli` on PyPI is a different project.

### Set up on a new machine

```
uv tool install graphifyy
graphify hook install
```

The Claude Code skill and hooks are already committed in `.claude/`. `graphify hook install` adds local git hooks that refresh the graph after commits, checkouts, merges and rebases. Git hooks are not shared through the repo, so run it once per clone.

### Everyday commands

| Command | Use |
|---|---|
| `graphify update .` | Refresh the graph. Run before each commit. |
| `graphify query "how does drag start"` | Broad question across files |
| `graphify def NAME` | Where something is defined |
| `graphify callers NAME` | What calls it |
| `graphify section "Safety rules"` | Print one section of a doc |

### See the graph

```
start graphify-out\graph.html
```

This opens an interactive map in the browser. It is a local file, with no account or website involved. The page loads its drawing library from unpkg.com, so it needs an internet connection to draw. The file is not committed. If it is missing, run `graphify update .` first.

`graphify-out/GRAPH_REPORT.md` is a text summary that can be read in any editor or on GitHub.

### What it stores

`graphify-out/graph.json` and `graphify-out/GRAPH_REPORT.md` are committed. Everything else in that folder is ignored and can be rebuilt. The graph is most useful once there is code. With docs only, it mainly maps headings.

## Python environment

Because the repo is inside OneDrive, the environment lives outside it. Run the first line in every new PowerShell window, or set it once in Windows.

```
$env:UV_PROJECT_ENVIRONMENT = "$env:LOCALAPPDATA\wisp\venv"
uv sync
```

## Running Wisp from source

| Command | What it does |
|---|---|
| `uv run python -m wisp --debug` | Opens the camera window with the hand and numbers drawn on it. Esc, Q or the close button ends it. |
| `uv run python -m wisp --measure 10` | Prints speed, delay and CPU use after 10 seconds. No window. |
| `uv run python -m wisp --list-cameras` | Prints camera names |
| `uv run pytest` | Runs the tests. They need no camera. |

Add `--camera "part of the name"` to use a specific camera.

## Building the package

```
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

The app goes to `%LOCALAPPDATA%\wisp\dist\wisp`, with a zip beside it. The script prints both sizes.
