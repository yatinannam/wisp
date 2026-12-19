# Graph Report - wisp  (2026-12-19)

## Corpus Check
- 13 files · ~9,306 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 3 file(s) not represented in the graph (top: (none) 3)

## Summary
- 108 nodes · 112 edges · 11 communities (9 shown, 2 thin omitted)
- Extraction: 100% EXTRACTED · 0% INFERRED · 0% AMBIGUOUS
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1d2840d2`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Wisp
- Wisp — Hand-Gesture Cursor Control for Windows
- Wisp v1 design
- Decisions
- docs/README.md
- Gesture specification
- Research (M0)
- Graphify (knowledge graph)
- Answers to the research questions
- Wisp
- .claude/CLAUDE.md

## God Nodes (most connected - your core abstractions)
1. `Decisions` - 13 edges
2. `Wisp v1 design` - 12 edges
3. `Wisp — Hand-Gesture Cursor Control for Windows` - 12 edges
4. `Answers to the research questions` - 9 edges
5. `Gesture specification` - 7 edges
6. `Research (M0)` - 7 edges
7. `Projects studied` - 6 edges
8. `Wisp` - 5 edges
9. `Graphify (knowledge graph)` - 5 edges
10. `7. Scope` - 5 edges

## Surprising Connections (you probably didn't know these)
- None detected - all connections are within the same source files.

## Communities (11 total, 2 thin omitted)

### Community 0 - "Wisp"
Cohesion: 0.14
Nodes (11): Credits, Included in this repository, Studied for ideas only, 2026-12-19: Brief review and project setup, 2026-12-19: M0 research, Work log, Documentation, Licence (+3 more)

### Community 1 - "Wisp — Hand-Gesture Cursor Control for Windows"
Cohesion: 0.11
Nodes (18): 10. Acceptance criteria for v1, 11. Working rules for Claude Code, 1. Goal, 2. Constraints (hard), 3.1 Projects to study (minimum list; find more), 3.2 Research questions to answer, 3. Phase 0 — Research first (do this before coding), 4. Tech stack (default; change only with a reason from research) (+10 more)

### Community 2 - "Wisp v1 design"
Cohesion: 0.17
Nodes (12): Anti-goals, Approaches considered, Architecture, Constraints, Findings that shape the build, Goals, Intent, Latency budget (+4 more)

### Community 3 - "Decisions"
Cohesion: 0.15
Nodes (13): D10. Design approved, D11. Tracking library and package size, D12. What happens when the hand is lost for a moment, D1. How a drag starts, D2. When the first tap's click is sent, D3. Stack, D4. Tray icon and global hotkey, D5. Overlay toolkit (+5 more)

### Community 5 - "Gesture specification"
Cohesion: 0.29
Nodes (7): Gesture specification, Gestures, How tap, double-click and drag are told apart, Safety rules, Settings, States, Tests required at M3

### Community 6 - "Research (M0)"
Cohesion: 0.14
Nodes (14): Closest competitors, Commercial and packaged products, Features to adopt, Hand tracking, Industry guidance, Limits of this research, Measurements on the target laptop, Mouse input (+6 more)

### Community 7 - "Graphify (knowledge graph)"
Cohesion: 0.29
Nodes (7): Everyday commands, Graphify (knowledge graph), Python environment, See the graph, Set up on a new machine, Tooling, What it stores

### Community 8 - "Answers to the research questions"
Cohesion: 0.22
Nodes (9): 1. Stable cursor movement, 2. Clicks that do not move the cursor, 3. Telling tap, hold, move and drag apart, 4. Smallest practical packaging, 5. Windows input method, 6. MediaPipe Gesture Recognizer, 7. What users complain about, Answers to the research questions (+1 more)

### Community 9 - "Wisp"
Cohesion: 0.50
Nodes (3): graphify, Rules, Wisp

## Knowledge Gaps
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `Research (M0)` connect `Research (M0)` to `docs/README.md`, `Answers to the research questions`?**
  _High betweenness centrality (0.337) - this node is a cross-community bridge._
- **Should `Wisp` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._
- **Why does `Wisp — Hand-Gesture Cursor Control for Windows` connect `Wisp — Hand-Gesture Cursor Control for Windows` to `docs/README.md`?**
  _High betweenness centrality (0.273) - this node is a cross-community bridge._
- **Should `Wisp — Hand-Gesture Cursor Control for Windows` be split into smaller, more focused modules?**
  _Cohesion score 0.1111111111111111 - nodes in this community are weakly interconnected._
- **Why does `Decisions` connect `Decisions` to `docs/README.md`?**
  _High betweenness centrality (0.200) - this node is a cross-community bridge._
- **Should `Research (M0)` be split into smaller, more focused modules?**
  _Cohesion score 0.14285714285714285 - nodes in this community are weakly interconnected._