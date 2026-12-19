# Graph Report - wisp  (2026-12-19)

## Corpus Check
- 33 files · ~15,392 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 6 file(s) not represented in the graph (top: (none) 3, .spec 1, .lock 1)

## Summary
- 359 nodes · 655 edges · 18 communities (16 shown, 2 thin omitted)
- Extraction: 93% EXTRACTED · 7% INFERRED · 0% AMBIGUOUS · INFERRED: 45 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `27c09ee1`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Wisp
- Wisp — Hand-Gesture Cursor Control for Windows
- Wisp v1 design
- Decisions
- Camera
- Pipeline
- Research (M0)
- test_tracker.py
- power.py
- Wisp
- .claude/CLAUDE.md
- test_stats.py
- test_camera.py
- tracker.py
- camera.py
- wisp
- Files
- Graphify (knowledge graph)

## God Nodes (most connected - your core abstractions)
1. `Camera` - 19 edges
2. `Decisions` - 18 edges
3. `main()` - 18 edges
4. `RateMeter` - 14 edges
5. `FakeCapture` - 14 edges
6. `CameraError` - 13 edges
7. `DelayMeter` - 13 edges
8. `Pipeline` - 13 edges
9. `Wisp v1 design` - 12 edges
10. `Wisp — Hand-Gesture Cursor Control for Windows` - 12 edges

## Surprising Connections (you probably didn't know these)
- `Task 2: Camera` --references--> `CameraError`  [INFERRED]
  docs/plans/M1-tracking.md → wisp/camera.py
- `Task 4: Debug window and command line` --references--> `draw()`  [INFERRED]
  docs/plans/M1-tracking.md → wisp/debug.py
- `Task 5: Real measurements and package check` --references--> `main()`  [INFERRED]
  docs/plans/M1-tracking.md → wisp/__main__.py
- `test_low_light_warning_names_the_frame_rate()` --calls--> `low_light_warning()`  [EXTRACTED]
  tests/test_stats.py → wisp/stats.py
- `test_no_low_light_warning_at_full_speed_or_while_starting()` --calls--> `low_light_warning()`  [EXTRACTED]
  tests/test_stats.py → wisp/stats.py

## Import Cycles
- None detected.

## Communities (18 total, 2 thin omitted)

### Community 0 - "Wisp"
Cohesion: 0.08
Nodes (22): Credits, Included in this repository, Libraries Wisp uses, Studied for ideas only, Gesture specification, Gestures, How tap, double-click and drag are told apart, Safety rules (+14 more)

### Community 1 - "Wisp — Hand-Gesture Cursor Control for Windows"
Cohesion: 0.11
Nodes (18): 10. Acceptance criteria for v1, 11. Working rules for Claude Code, 1. Goal, 2. Constraints (hard), 3.1 Projects to study (minimum list; find more), 3.2 Research questions to answer, 3. Phase 0 — Research first (do this before coding), 4. Tech stack (default; change only with a reason from research) (+10 more)

### Community 2 - "Wisp v1 design"
Cohesion: 0.17
Nodes (12): Anti-goals, Approaches considered, Architecture, Constraints, Findings that shape the build, Goals, Intent, Latency budget (+4 more)

### Community 3 - "Decisions"
Cohesion: 0.11
Nodes (18): D10. Design approved, D11. Tracking library and package size, D12. What happens when the hand is lost for a moment, D13. Keep Windows from slowing Wisp down, D14. D11 and D12 confirmed, D15. Merging, D16. Hand model in the repo, D17. Listing cameras by name (+10 more)

### Community 4 - "Camera"
Cohesion: 0.19
Nodes (3): make_camera(), make(), Camera

### Community 5 - "Pipeline"
Cohesion: 0.08
Nodes (9): FakeCamera, running(), factory(), SlowTracker, test_a_lost_result_does_not_stop_tracking_for_good(), _finish(), test_cpu_is_a_share_of_the_whole_processor(), Pipeline (+1 more)

### Community 6 - "Research (M0)"
Cohesion: 0.09
Nodes (23): 1. Stable cursor movement, 2. Clicks that do not move the cursor, 3. Telling tap, hold, move and drag apart, 4. Smallest practical packaging, 5. Windows input method, 6. MediaPipe Gesture Recognizer, 7. What users complain about, Answers to the research questions (+15 more)

### Community 7 - "test_tracker.py"
Cohesion: 0.11
Nodes (14): test_no_emojis_in_the_repo(), test_no_pictures_or_videos_are_committed(), tracked_files(), blank(), Results, results(), test_blank_frame_has_no_hand_and_keeps_its_frame_details(), test_frames_in_the_same_millisecond_are_accepted() (+6 more)

### Community 8 - "power.py"
Cohesion: 0.25
Nodes (8): test_full_speed_is_kept_only_while_running(), restore(), test_normal_behaviour_can_be_restored(), test_windows_stops_slowing_wisp_down_while_tracking(), allow_background_slowdown(), _send(), slowdown_is_blocked(), _State

### Community 9 - "Wisp"
Cohesion: 0.50
Nodes (3): graphify, Rules, Wisp

### Community 11 - "test_stats.py"
Cohesion: 0.10
Nodes (14): test_a_frozen_camera_is_not_blamed_on_the_light(), test_delay_meter_forgets_old_values(), test_delay_meter_reports_median_and_p95(), test_empty_delay_meter_has_no_values(), test_low_light_warning_names_the_frame_rate(), test_no_low_light_warning_at_full_speed_or_while_starting(), test_rate_falls_to_zero_when_the_camera_stalls(), test_rate_is_right_before_the_window_has_filled() (+6 more)

### Community 12 - "test_camera.py"
Cohesion: 0.13
Nodes (19): FakeCapture, test_a_short_glitch_does_not_reopen_the_camera(), test_an_opencv_error_while_reading_counts_as_a_failed_read(), test_camera_is_found_by_part_of_its_name_in_any_case(), test_fps_follows_the_frames_that_arrive(), test_lost_camera_is_released_and_reopened(), test_next_frame_times_out_without_a_new_frame(), test_no_cameras_is_a_clear_error() (+11 more)

### Community 13 - "tracker.py"
Cohesion: 0.14
Nodes (10): result_at(), test_draw_leaves_the_camera_frame_alone(), test_hand_is_drawn_on_the_mirrored_side(), test_landmarks_outside_the_frame_do_not_crash(), test_picture_is_mirrored(), describe(), draw(), show() (+2 more)

### Community 14 - "camera.py"
Cohesion: 0.09
Nodes (24): FakePipeline, fakes(), test_camera_in_use_is_a_message_and_everything_is_stopped(), test_escape_closes_the_window_and_stops_the_camera(), test_list_cameras_prints_names_and_marks_virtual_ones(), test_measure_prints_the_numbers_and_the_warning(), test_measure_separates_delay_with_and_without_a_hand(), snapshot() (+16 more)

### Community 16 - "Files"
Cohesion: 0.22
Nodes (9): Files, Global constraints, M1 Tracking Implementation Plan, Review focus, Task 1: Project setup and meters, Task 2: Camera, Task 3: Tracker and pipeline, Task 4: Debug window and command line (+1 more)

### Community 17 - "Graphify (knowledge graph)"
Cohesion: 0.22
Nodes (9): Building the package, Everyday commands, Graphify (knowledge graph), Python environment, Running Wisp from source, See the graph, Set up on a new machine, Tooling (+1 more)

## Knowledge Gaps
- **1 isolated node(s):** `wisp`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 166 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **2 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `M1 Tracking Implementation Plan` connect `Files` to `Wisp`?**
  _High betweenness centrality (0.428) - this node is a cross-community bridge._
- **Are the 3 inferred relationships involving `main()` (e.g. with `Task 5: Real measurements and package check` and `.start()`) actually correct?**
  _`main()` has 3 INFERRED edges - model-reasoned connections that need verification._
- **What connects `wisp` to the rest of the system?**
  _1 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Wisp` be split into smaller, more focused modules?**
  _Cohesion score 0.07954545454545454 - nodes in this community are weakly interconnected._
- **Why does `main()` connect `camera.py` to `Camera`, `Pipeline`, `test_camera.py`, `tracker.py`, `Files`?**
  _High betweenness centrality (0.196) - this node is a cross-community bridge._
- **Should `Wisp — Hand-Gesture Cursor Control for Windows` be split into smaller, more focused modules?**
  _Cohesion score 0.1111111111111111 - nodes in this community are weakly interconnected._
- **Should `Decisions` be split into smaller, more focused modules?**
  _Cohesion score 0.1111111111111111 - nodes in this community are weakly interconnected._