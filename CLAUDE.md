# Wisp

Windows app that controls the mouse with one hand through the webcam. Read `docs/DESIGN.md` first, then the latest entry in `docs/WORKLOG.md`.

## Rules

- No emojis anywhere: code, interface text, docs, commit messages, pull requests. This includes generated attribution lines, so drop the emoji from those.
- Document everything in `docs/`, in the same commit as the work. Every session adds an entry to `docs/WORKLOG.md`. `docs/README.md` says which other file to update for which kind of change.
- Never save camera frames to disk, even in debug mode. Landmark JSON only.
- Check a project's licence before reusing its code, and credit it in `CREDITS.md`. No GPL code.
- Ask before adding a dependency over 20 MB or with a non-permissive licence.
- Design choices with more than one reasonable option go in `docs/DECISIONS.md` with the reason.
- One branch and pull request per milestone, small commits. Always merge finished work into `main` once its checks pass, without asking again. After each milestone, run the tests and report measured FPS, CPU and latency.
- M0 ends with the "Features to adopt" table. Stop there for review.
- The repo is inside OneDrive. Keep virtual environments and build output in `%LOCALAPPDATA%\wisp`.
- Do not commit `graphify-out/`. Git hooks keep it fresh on each machine.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, use the graph before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. For a precise structural lookup, run a terse `file:line` command — `graphify def NAME`, `graphify callers NAME` / `graphify callees NAME` (add `--depth 3` for callers of callers), `graphify chain FROM TO`, `graphify importers FILE`, `graphify tests NAME`, or `graphify outline FILE`; `callers` already cross-checks with rg, so do not grep again to confirm. Use `graphify query "<question>"` for a broad question about how a feature spans files. Read raw files only for the lines these commands point to. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
