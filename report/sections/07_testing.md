## 7. Testing

### 7.1 Approach

Correctness and timing are kept apart. `tests/` proves that each algorithm is right; `experiments/` measures speed, using inputs that the tests have already checked.

- **Tests first.** Each algorithm task started with its tests.
- **Oracles.** Property tests with `hypothesis` compare each algorithm with a simple, trusted oracle: `heapq` for the heap, `sorted()` for the sorts, brute force for the knapsack and refuelling DP, and Bellman-Ford for Dijkstra and A*. These library tools are allowed in `tests/` only.
- **Headless.** `tests/conftest.py` sets the SDL video and audio drivers to `dummy`, so screen and sound tests run without a window or a sound card, including in CI.
- **CI.** Every pull request runs `ruff check`, `ruff format --check` and `pytest -q`. A pull request merges only after CI passes and one teammate approves it.

### 7.2 Coverage by area

Test counts below are from `main` at the time of writing: 1,111 tests in total, all passing. Each `hypothesis` property test counts once, although it runs many generated cases; parametrized tests count once per case.

| Area | Files | Tests | Cases covered |
| --- | --- | --- | --- |
| Graph and track | `test_graph.py`, `test_track_io.py`, `test_models.py`, `test_circuits.py` | 41 | Directed and undirected roads, blocked edges, malformed track files, every circuit meets the spec minimums, every car finishes 3 laps inside the time cap |
| Traversal | `test_traversal.py` | 22 | Single vertex, disconnected, cyclic, dead ends, BFS minimum edge count (S–T vs S–A–B–T), unreachable target |
| Shortest paths and routing | `test_shortest_path.py`, `test_routing.py`, `test_cost.py` | 524 | Source = target, unreachable, blocked edge, equal-cost paths, zero weights, A* equals Dijkstra and Bellman-Ford, checkpoint order |
| Resources | `test_knapsack.py`, `test_refuel.py` | 26 | Zero-cost items, capacity limit, full tank, no station, infeasible plan; DP equals brute force |
| Generation | `test_mst.py`, `test_backtracking.py`, `test_track_generator.py`, `test_track_validator.py` | 27 | MST weight equals a brute-force check, pruning rules, valid seeds, rejected bad candidates |
| Heap and events | `test_heap.py`, `test_scheduler.py`, `test_bus.py`, `test_effects.py` | 50 | Ties by sequence number, lazy cancellation, heap order equals `heapq`, overlapping effects |
| Race engine | `test_rules.py` and the rest of `tests/engine/` (race, opponents, player, pickups, pickup planner, resources, championship, motion, progress, race log) | 77 | Checkpoint order, refuelling, waiting and DNF, opponent policies, deterministic race log, championship points |
| Sorting and ranking | `test_sorting.py`, `test_topk.py`, `test_comparator.py` | 23 | Empty, single, random, sorted, reverse, duplicate-heavy; all sorts agree; top-k equals a full-sort prefix; racer id breaks the last tie |
| Instrumentation and layers | `test_instrumentation.py`, `test_import_layers.py` | 11 | Counters and traces match; no-op hooks cost under 5%; layer and library rules |
| Experiments and tools | `tests/experiments/`, `test_make_zip.py`, `test_build_report.py`, `test_main.py` | 35 | Warm-up and run counts, CSV fields, seeded inputs repeat exactly, each experiment runs at small sizes, ZIP holds committed files only and leaves out team notes, report covers every section, headless result labels |
| Screens | `tests/ui/` (outside `lab/` and `explorer/`) | 66 | Scene stack, camera, themes, widgets, menus, settings saved and loaded, racing HUD, dashboard, sounds per action |
| Track Explorer | `tests/ui/explorer/` | 43 | Source and target picks, reachable set, route comparison, Custom preset, road closures |
| Algorithm Lab | `tests/ui/lab/` | 102 | Every algorithm steps forward and back on every circuit; each replay ends at the function's real result |
| Effects and sound | `tests/fx/`, `test_gen_sfx.py`, `test_vfx_debug.py` | 64 | Tweens, particle budget, event-to-effect mapping, reduced motion, cooldowns, ducking, generated files |

### 7.3 Notable checks

- **One implementation.** The Lab replay tests compare the replayed final state with the real return value: the sorted list, the heap pop order, the DP table and chosen items, the search path and the MST. A second copy of an algorithm for display would fail them.
- **All sorts agree.** Merge, Quick and Heap Sort return identical rankings on every input kind, because the comparator is a strict total order.
- **Tracing is cheap.** With no counters or tracer, each algorithm checks one boolean per step. A timing test keeps the overhead under 5%.
- **Determinism.** Inputs, quick sort pivots and generated tracks all take a seeded `random.Random`. The same seed gives the same result in every run.

### 7.4 Known gaps

- Two timing tests, for tracing overhead and for the particle budget per frame, can fail on a heavily loaded machine. Both pass when run alone and in CI.
- Screen tests check behaviour (keys, scene changes, sounds requested), not pixels. Visual checks were done by hand from screenshots.
