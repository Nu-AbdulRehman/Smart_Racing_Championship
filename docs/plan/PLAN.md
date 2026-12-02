# Smart Racing Championship – Implementation Plan

Dec 2, 2026 · @Haider Ali

## Overview

Smart Racing Championship is a 2D top-down graph-racing game in Python 3.11+ on pygame-ce. Every one of the 12 mandatory algorithms is hand-written once and called by both gameplay and the Algorithm Lab. This plan is the brief that Claude Code agents build from. It fixes the architecture, the contracts between modules, who owns each task, and the acceptance criteria. The agents write the code.

**Design rules every agent follows**

1. **One implementation per algorithm.** The game, the Algorithm Lab, the tests and the experiments all import the same function. The Lab replays a trace that the function emits; it never re-implements the algorithm.
2. **Headless core.** `core/`, `algorithms/` and `engine/` never import pygame. Gameplay can then be tested, timed and replayed without a window.
3. **Determinism.** Random choices go through an explicitly seeded `random.Random` object. Same track + same seed + same inputs = same race, byte-for-byte in the race log.
4. **No library shortcuts in graded code.** No `heapq`, `sorted()`/`list.sort()`, `networkx`, `bisect` or `functools.cmp_to_key` inside `algorithms/`. Those are allowed only in `tests/` as oracles.
5. **Instrumented.** Every algorithm takes an optional `Counters` object and an optional `Tracer`. Experiment counters and Lab animation come from the same hooks.
6. **Engine talks to presentation only through events.** The engine publishes `GameEvent`s on a bus. VFX, SFX and HUD subscribe. Rendering never mutates game state.

**Scope to build:** 3 hand-made circuits plus 1 generated circuit, 1 human player and 3 deterministic AI opponents, 5 screens, 12 algorithms, 5 experiments, all 3 advanced challenges, a technical report (PDF), and the submission ZIP.

## Team roles and ownership

Work is split by layer so each member owns a vertical slice: their algorithms, the gameplay that uses them, their screen, and their experiments. That matches what each person must explain in the viva.

| Member | GitHub | Role | Algorithms owned | Engine / UI owned | Experiments | Report sections |
| --- | --- | --- | --- | --- | --- | --- |
| Member 1 | Demidoga | Track and routing lead | BFS, DFS, Dijkstra, A\*, Prim (MST), Backtracking | `core/graph.py`, `core/cost.py`, track JSON files, generator + validator, checkpoint-aware router, Track Explorer screen | Exp 1 (BFS/DFS), Exp 2 (Dijkstra/A\*) | 4 (graph model, cost normalization), Act 1, Act 2, Act 4 (MST/backtracking), Challenges 1 and 2 |
| Member 2 | MTH99910 | Race engine lead | Min-heap priority queue, 0/1 Knapsack DP, Refuelling DP, Greedy | Race engine, event scheduler + effects, fuel/nitro rules, 3 AI opponents, recovery policy, Racing screen + HUD | Exp 3 (DP/Greedy), Exp 4 (Event PQ) | Game rules, Act 3, Act 4 (events), integration section |
| Member 3 | Nu-Abdul Rehman | Presentation and championship lead | Merge Sort, Quick Sort (3-way), Heap Sort, top-k | App shell + scene manager, Main Menu, Algorithm Lab, Championship Dashboard, championship scoring + comparator, all VFX and SFX, packaging | Exp 5 (Sorting/top-k), shared benchmark harness | Architecture, Act 5, Challenge 3, testing summary, final PDF assembly |

**Shared ownership**

- **Interface contracts (Phase 0):** Member 1 writes `core/graph.py` and `core/models.py`. Member 2 writes the `GameEvent` bus and `engine` API stubs. Member 3 writes `core/instrumentation.py` (Counters, Tracer) and `ui/` scaffolding. All three review and approve the contracts PR before anyone builds on it.
- **Reviews:** every PR is reviewed by one other member, rotating (M1 → M2 → M3 → M1). The reviewer must be able to explain the change, which doubles as viva preparation.
- **Viva:** each member gives a 2-minute walkthrough of one teammate's algorithm during a mock viva before submission.

## Architecture and repository layout

The code is four layers with one-way imports: `core` ← `algorithms` ← `engine` ← `ui`/`fx`. A CI check (an import-linter contract, or a simple pytest that scans imports) fails the build if a lower layer imports a higher one or imports pygame.

**Libraries**

| Library | Version | Used for | Where allowed |
| --- | --- | --- | --- |
| pygame-ce | 2.5+ | Window, rendering, input, audio mixer | `ui/`, `fx/`, `main.py` only |
| numpy | 1.26+ | Procedural SFX synthesis; array maths in VFX | `fx/`, `tools/` only (not in graded algorithms) |
| matplotlib | 3.8+ | Experiment charts | `experiments/` only |
| pytest, hypothesis | latest | Unit, property and integration tests | `tests/` |
| ruff | latest | Lint + format | CI |
| pyinstaller (optional) | latest | Single-folder executable for submission | `tools/` |
| pandoc or Typst | latest | Markdown report → PDF | `report/` |

Standard library only for `core/`, `algorithms/` and `engine/`: `dataclasses`, `enum`, `json`, `math`, `random`, `time`, `typing`. Acknowledge all third-party libraries and any CC0 assets in `assets/CREDITS.md` and in the report.

**Repository tree**

```
smart-racing/
├─ main.py                     # entry point: python main.py [--headless] [--seed N]
├─ requirements.txt
├─ README.md                   # install, run, controls, test, experiment commands
├─ CLAUDE.md                   # agent rules (only file besides AGENTS.md that may mention agents)
├─ AGENTS.md                   # same rules for any other coding agent
├─ config/
│  ├─ rules.json               # frozen game constants (fuel, nitro, laps, stop time)
│  ├─ cost_presets.json        # Balanced / Speed / Economy / Safety weights + reference values
│  ├─ scoring.json             # points table, bonus rules
│  ├─ vfx.json                 # particle emitter presets (colours come from config/themes/)
│  └─ sfx.json                 # event → sound mapping, volumes, cooldowns
├─ data/
│  ├─ tracks/                  # circuit_harbor.json, circuit_mountain.json, circuit_city.json
│  ├─ opponent_routes/         # fixed main route + detours per circuit (Opponent 1)
│  └─ event_scripts/           # scheduled race events per circuit
├─ assets/
│  ├─ fonts/ sprites/ sfx/ music/
│  └─ CREDITS.md
├─ src/srace/
│  ├─ core/
│  │  ├─ graph.py              # Vertex, Edge, Graph (adjacency lists), dynamic updates
│  │  ├─ effects.py            # ActiveEffect stack per edge/vertex, effective-state resolver
│  │  ├─ models.py             # Racer, RaceResult, ChampionshipEntry, Event, enums
│  │  ├─ cost.py               # normalization, presets, cost(e), A* lower-bound ratio
│  │  ├─ rules.py              # loads/freezes rules.json
│  │  ├─ comparator.py         # the single championship total order
│  │  ├─ instrumentation.py    # Counters, Tracer, TraceStep
│  │  └─ track_io.py           # JSON load/save + schema validation
│  ├─ algorithms/
│  │  ├─ traversal.py          # bfs, dfs, components, cycle detection, dead ends, bounded paths
│  │  ├─ shortest_path.py      # dijkstra, astar, heuristics
│  │  ├─ routing.py            # checkpoint-ordered leg planner, route comparison
│  │  ├─ heap.py               # MinHeap (generic key fn, counters, lazy delete)
│  │  ├─ knapsack.py           # dp_knapsack, greedy_knapsack, brute_force_knapsack
│  │  ├─ refuel.py             # refuelling DP
│  │  ├─ mst.py                # prim (+ union-find only if Kruskal is chosen)
│  │  ├─ backtracking.py       # constraint placement of checkpoints/services/obstacles
│  │  ├─ track_generator.py    # pipeline: vertices → candidates → MST → extras → placement
│  │  ├─ track_validator.py    # playability checks with reasons
│  │  ├─ sorting.py            # merge_sort, quick_sort_3way, heap_sort
│  │  └─ topk.py               # size-k heap top-k and heapify+extract top-k
│  ├─ engine/
│  │  ├─ bus.py                # GameEvent types + publish/subscribe
│  │  ├─ race.py               # RaceEngine: fixed-step sim, laps, checkpoints, finish, DNF
│  │  ├─ motion.py             # car progress along edges, speed, nitro
│  │  ├─ scheduler.py          # EventScheduler on MinHeap, apply/expire/cancel
│  │  ├─ resources.py          # fuel use, refuel stops, nitro charges, planner calls
│  │  ├─ opponents.py          # FixedRouteAI, ShortcutAI, ShortestDistanceAI
│  │  ├─ player.py             # PlayerController: intersection choices, nitro, refuel
│  │  ├─ recovery.py           # wait / reroute / DNF policy
│  │  ├─ championship.py       # points, standings, uses sorting + top-k
│  │  └─ race_log.py           # deterministic log + hash for replay tests
│  ├─ ui/
│  │  ├─ app.py                # main loop, scene stack, fixed-step accumulator
│  │  ├─ theme.py              # palette, fonts, sizes
│  │  ├─ camera.py             # follow, zoom, shake, world↔screen
│  │  ├─ track_renderer.py     # cached static track surface + dynamic overlays
│  │  ├─ widgets/              # button, panel, table, slider, dropdown, toast, graph_view
│  │  └─ scenes/               # main_menu, settings, track_explorer, racing, algorithm_lab, dashboard
│  └─ fx/
│     ├─ tween.py              # easing functions, tweens
│     ├─ particles.py          # pooled particle system + emitters
│     ├─ vfx.py                # VFXDirector: GameEvent → visual effects
│     ├─ audio.py              # SoundManager: channels, buses, cooldowns, ducking, panning
│     └─ sfx_director.py       # GameEvent → sounds
├─ tests/                      # mirrors src layout; conftest sets SDL dummy drivers
├─ experiments/
│  ├─ harness.py               # warm-up, N runs, perf_counter_ns, gc control, CSV out
│  ├─ gen_inputs.py            # seeded graph / item / event / record generators
│  ├─ exp1_traversal.py … exp5_sorting.py
│  ├─ plot.py
│  └─ results/raw/  results/charts/
├─ tools/
│  ├─ gen_sfx.py               # procedural WAV generation (numpy)
│  ├─ gen_track.py             # CLI for the generator (Challenge 1)
│  └─ make_zip.py              # builds 24I-XXXX_24I-YYYY_24I-ZZZZ_Section.zip
└─ report/
   ├─ report.md  figures/
   └─ report.pdf
```

**Runtime loop.** `ui/app.py` runs rendering at 60 FPS and steps the engine at a fixed 60 Hz in simulated time, with a time-scale control (1×, 2×, 4×, pause). The engine exposes `step(dt)`, `snapshot()` and a `bus`. Headless mode (`--headless`) runs a whole race with no window, for tests and replays.

**Algorithm Lab integration.** An algorithm called with a `Tracer` appends `TraceStep(kind, payload, counters_snapshot)` records, such as `visit`, `enqueue`, `relax`, `heap_push`, `dp_cell`, `compare`, `swap`. The Lab calls the same function on the current track or data, collects the trace, then steps forward and back through it. With no tracer the hooks are a no-op, so gameplay and timing pay almost nothing.

## Core data model, cost and rules

The graph is stored as adjacency lists, built once per circuit. Dynamic changes only flip flags or push and pop effects; the graph is never rebuilt. Owner: Demidoga, except the effect resolver (MTH99910).

**Graph**

- `Vertex(id, x, y, type, checkpoint_order, active)`. `type` is an Enum: START, FINISH, CHECKPOINT, INTERSECTION, FUEL\_STATION, NITRO\_PICKUP, DEAD\_END. Start and finish can be the same vertex for a loop circuit.
- `Edge(id, u, v, distance, base_time, fuel_cost, difficulty, status, is_shortcut, directed, polyline)`. `polyline` is a list of points used only for drawing curved roads. `distance` must be at least the straight-line length between the endpoints, so the A\* heuristic stays admissible. The track loader asserts this. Static obstacles placed by the generator or the track file are stored on the edge as a permanent obstacle\_penalty between 0 and 1; it feeds O(e) and never expires.
- `Graph`: `vertices: dict[int, Vertex]`, `edges: dict[int, Edge]`, `adj: dict[int, list[int]]` (vertex id → outgoing edge ids; an undirected edge is listed at both ends). Methods: `neighbors(v)` yields `(edge, other_vertex)` and skips BLOCKED edges unless asked not to, plus `set_edge_status`, `set_vertex_active` and `effective(edge)`.
- `effects.py`: each edge or vertex keeps a list of `ActiveEffect(effect_id, kind, value, expires_at)`. The resolver combines them in a fixed order: (1) any BLOCK makes the edge Blocked; (2) difficulty = base + the largest active oil penalty; (3) speed cap = the smallest active cap. The edge's status field follows from the same effects: Blocked while any block is active, Restricted while any speed cap or oil effect is active, otherwise Open. Removing one effect recomputes from what is left, so overlapping effects never erase each other.

**Records** (dataclasses in `core/models.py`): `Racer`, `RaceResult`, `ChampionshipEntry`, `Event`, with exactly the fields listed in spec section 3.2. Racer also gets runtime-only fields: `edge_id`, `edge_progress`, `route: list[int]`, `checkpoints_done`, `nitro_active_until`, `status` (RACING, REFUELLING, WAITING, FINISHED, DNF).

**Track file** (`data/tracks/*.json`): `{name, seed, vertices[], edges[], laps, start_vertex, lap_boundary_vertex, checkpoint_sequence[], opponent_routes{}, event_script[]}`. `track_io.py` validates the schema and runs `track_validator` on load.

**Route cost.** Every attribute is divided by a per-circuit reference value: the 95th percentile of that attribute over the circuit's edges, stored in the track file. That puts each term roughly in the range 0 to 1.

```latex
\mathrm{cost}(e) = w_d\frac{D(e)}{D_{ref}} + w_t\frac{T_{eff}(e)}{T_{ref}} + w_f\frac{F_{eff}(e)}{F_{ref}} + w_r\frac{\mathrm{diff}_{eff}(e)-1}{4} + w_o\,O(e)
```

- `T_eff` is the edge length divided by the minimum of normal speed and any active speed cap. `F_eff` is fuel cost × (1 + 0.1 × (difficulty − 1)). O(e) is the edge's static obstacle penalty, plus 0.5 while an oil effect is active, capped at 1.
- The panel shows the player the same `cost(e)` sum that Dijkstra/A\* minimize, broken into its five terms.
- Effects can only raise a cost. So the A\* ratio `k = min over edges of base_cost(e) / euclid(u, v)` is computed once per circuit and preset, and stays a valid lower bound during a race. `h(v) = k · euclid(v, target)` is admissible and also consistent, because `k · euclid` satisfies the triangle inequality on every edge. A\* therefore never reopens closed vertices. If `k` is 0, use `h = 0`. Planned costs always use normal speed: nitro never lowers a planned cost, so k stays a valid lower bound.

| Preset | w\_d | w\_t | w\_f | w\_r | w\_o |
| --- | --- | --- | --- | --- | --- |
| Balanced | 0.20 | 0.25 | 0.20 | 0.20 | 0.15 |
| Speed | 0.10 | 0.60 | 0.05 | 0.15 | 0.10 |
| Economy | 0.15 | 0.10 | 0.60 | 0.10 | 0.05 |
| Safety | 0.10 | 0.10 | 0.10 | 0.40 | 0.30 |

These are starting weights. The City Grid circuit must be tuned until Speed and Safety pick different routes, and that weight set is then frozen.

**Frozen rules** (`config/rules.json`, loaded read-only):

| Constant | Value |
| --- | --- |
| Max fuel | 100 units (whole units; edge fuel costs are rounded at load so the DP uses integers) |
| Fuel per edge | fuelCost × (1.0 + 0.1 × (difficulty − 1)); ×2 while nitro is active |
| Refuel | Up to 40 units per stop; fixed stop time 3.0 s for any purchase above 0 |
| Nitro | Max 3 charges; start with 1; 1.5× speed for 4 s per charge |
| AI refuel threshold | Below 25% fuel |
| Laps | 3 (Quick Race allows 1 to 3) |
| Time limit | 2× the leader's finish time, plus 30 s; a hard cap of 10 minutes if nobody finishes |
| Unfinished racers | Ranked by laps, checkpoints, elapsed time, racer id; they score points by finishing position |
| Recovery | Wait at the current vertex, re-planning every time an event fires; DNF after 60 s with no valid route, or when out of fuel with no reachable station |
| Points | 25, 18, 15, 12, 10, 8, 6, 4, 2, 1; +1 bonus for fastest lap |
| Finish order | By finish time; exact ties go to the lower racer id. In-race positions use laps, then checkpoints, then elapsed time, then racer id. |
| Fuel check | Checked before a car enters an edge. A car without enough fuel for the next edge stops, and the recovery policy applies. |
| Waiting time | The race clock keeps running while a racer waits or refuels; that time counts toward its total. The same policy applies to the player and all AIs, and each wait, reroute or DNF is written to the race log. |

**Race events** (`config/rules.json`, priorities and durations from spec section 4.5):

| Event | Effect | Duration | Priority |
| --- | --- | --- | --- |
| Road blockage | Edge Blocked, excluded from routing | Until a clear event | 1 |
| Shortcut open/close | Toggle shortcut Open/Blocked | Until reversed | 2 |
| Oil spill | Raise effective difficulty, reduce speed | 20 s | 3 |
| Speed restriction | Cap speed on an edge or region | 15 s | 4 |
| Fuel station availability | Activate or deactivate a station | 30 s | 5 |
| Nitro booster | Activate a pickup vertex | Until collected or 25 s | 6 |

Each temporary event schedules its own expiry event, with an id, at insert time.

## Algorithm implementation map

Each of the 12 algorithms has one owner and one module, and is used in at least one gameplay path. Signatures are contracts: agents may add optional keyword arguments but must not change positional ones. Every function also accepts `counters=None, tracer=None`.

| # | Algorithm | Owner | Module and signature | Where gameplay calls it | Lab visualization |
| --- | --- | --- | --- | --- | --- |
| 1 | BFS | Demidoga | `traversal.bfs(g, src, dst=None) -> BFSResult(dist_edges, parent, order)` | Track Explorer reachability; validator checks each checkpoint can reach the next | Queue strip, BFS layers coloured |
| 2 | DFS | Demidoga | `traversal.dfs(g, src)`, `components(g)`, `find_cycle(g)`, `dead_ends(g, finish)`, `bounded_simple_paths(g, s, t, max_paths=20, max_len=40)` | Explorer alternative-routes panel; validator cycle and dead-end checks | Stack strip, discovery/finish times, back edges red |
| 3 | Dijkstra | Demidoga | `shortest_path.dijkstra(g, src, dst, cost_fn) -> PathResult(path_edges, cost, expanded, relaxed, heap_ops)` | Player route planner; Opponent 3 (distance cost); reroute after a closure | Heap panel, tentative distances on nodes, relaxed edges flash |
| 4 | A\* | Demidoga | `shortest_path.astar(g, src, dst, cost_fn, h)` | Planner default for the player; side-by-side comparison with Dijkstra | Same as Dijkstra plus h and f shown on nodes |
| 5 | Dynamic programming | MTH99910 | `knapsack.dp_knapsack(items, budget) -> (value, chosen, table)`; `refuel.plan_refuel(stops, d, C, start_fuel, stop_time)` | Pre-race and on-demand pickup/refuel recommendation; AI refuel stop choice | DP table heatmap filling cell by cell, trace-back arrows |
| 6 | Greedy | MTH99910 | `knapsack.greedy_knapsack(items, budget)` | Shown next to DP in the resource panel ("quick pick" vs "optimal") | Ratio-sorted list, picks highlighted |
| 7 | Backtracking | Demidoga | `backtracking.place(graph, constraints, rng) -> Placement or None` | Track generator: places checkpoints, fuel stations, nitro, obstacles | Tentative placement, then an X with the pruning rule that rejected it |
| 8 | Prim (MST) | Demidoga | `mst.prim(vertices, candidate_edges) -> list[edge]` | Track generator backbone | Growing tree, frontier edges in the heap |
| 9 | Heap / priority queue | MTH99910 | `heap.MinHeap(key=...)`: `push`, `pop`, `peek`, `heapify`, `cancel(handle)` with lazy deletion | Race event scheduler; also used by Dijkstra, A\*, Prim, Heap Sort, top-k | Array plus tree view of the heap, sift-up and sift-down animation |
| 10 | Merge Sort | Nu-Abdul Rehman | `sorting.merge_sort(records, cmp) -> list` | Primary standings after every race | Bars or rows, merge writes |
| 11 | Quick Sort | Nu-Abdul Rehman | `sorting.quick_sort(records, cmp)`: 3-way partition, median-of-three pivot | "Verify ranking" button and Experiment 5 | Pivot highlighted, less / equal / greater regions |
| 12 | Heap Sort | Nu-Abdul Rehman | `sorting.heap_sort(records, cmp)` | Third ranking in the dashboard's consistency check | Heap build, then extractions |
| — | Top-k | Nu-Abdul Rehman | `topk.top_k_sized_heap(records, k, cmp)`, `topk.top_k_heapify(records, k, cmp)` | Live projected championship standings during a race (current points plus points for each racer's current position), ranked with the common comparator (Challenge 3); dashboard top-k view | Size-k heap with incoming records |

**Algorithm details agents must respect**

- **BFS/DFS.** DFS is iterative (explicit stack) to avoid Python's recursion limit on the generated graphs. A dead end is a non-mandatory vertex from which the finish cannot be reached without reversing. Compute it with an iterative DFS on the reversed graph from the finish (the spec assigns dead-end analysis to DFS), then take the reachable vertices that are not in that set. The bounded-path enumerator documents its `max_paths` and `max_len` caps.
- **Checkpoint-aware routing** (`routing.plan_route(g, racer_state, preset)`): run one search per leg, current vertex → next checkpoint → … → lap boundary, for the remaining laps. Recompute from the racer's current vertex when an edge on their route is blocked or its cost changes. Return `RoutePlan(legs, total_cost, breakdown)`. `compare_routes` returns the top 2–3 candidates: the Dijkstra optimum under each preset, plus a DFS-bounded alternative.
- **Dijkstra/A* tie-breaking.*\* Heap key is `(cost, vertex_id)`, so equal-cost paths come out the same every time. Skip stale heap entries (lazy deletion). Zero-weight edges are allowed.
- **Knapsack items** are optional pickups along the planned route. Item cost = extra detour time in tenths of a second; benefit = estimated time saved (nitro) or the fuel safety margin converted to seconds. The scalar is documented in the report. The planner rejects any plan that breaks tank capacity, pickup availability or checkpoint order. `brute_force_knapsack` lives in `tests/` and experiments only.
- **Greedy:** zero-cost items with positive benefit are taken first; zero-cost zero-benefit items are skipped; equal ratios go to the lower item id.
- **Refuel DP:** `dp[j][f]` is the minimum extra stop time arriving at stop j with f whole fuel units; purchases range over 0 ≤ a ≤ min(C−f, 40). At the destination no purchase is allowed; the first state uses the racer's actual fuel. Unreachable states are infinity. Complexity is O(m·C²) in the general form, O(m·C·40) with the purchase cap. With C = 100 that is fast enough to call during a race in Python. Edge fuel costs are rounded to whole units when a track loads. Experiment 3 also runs C = 1000 (tenths) to show how a finer unit grows the state space.
- **Heap events:** the key is the tuple `(trigger_time, priority, insertion_seq)`. `cancel` marks the event cancelled; `pop` discards cancelled entries when they reach the top.
- **Generator pipeline:** seeded points (Poisson-disc) → candidate edges (k-nearest, k=4, made connected) → Prim MST → add 20–30% extra edges for cycles, plus 2 shortcuts, then mark some edges one-way (directed reachability is re-checked by the validator) → backtracking placement → validator → retry up to 25 times. Pruning rules: fuel stations at most 3 legs apart along the main route; obstacles at least 2 edges apart; maximum degree 4; never put an obstacle on a bridge edge (bridges found by DFS low-link).
- **Validator** returns `ValidationReport(ok, reasons[])`. It checks ordered checkpoint reachability in the directed graph, the lap return, at least 2 alternative start→finish routes, at least 1 cycle, at least 1 dead end, at least 2 shortcuts, at least 10 checkpoints, at least 1 fuel station, 1 nitro pickup and 1 obstacle, at least 3 difficulty levels, and a feasible refuel plan. The Explorer shows a rejected candidate and its reasons (Challenge 1).
- **Comparator** (`core/comparator.py`): order by points (higher first), then wins (higher), then sum of finishing positions (lower), then best fastest lap (lower; none counts as infinity), then racer id (lower). It returns -1, 0 or 1 and counts its own calls. All three sorts and both top-k functions take this comparator and nothing else. In-race positions follow the race-progress order in the rules table. They are not championship rankings, so they never go through the graded sort or top-k functions.

## Screens and gameplay

The game opens at 1280×720 and can be resized. Screens are scenes on a stack managed by `ui/app.py`. Each scene implements `enter`, `exit`, `handle_event`, `update(dt)` and `draw(surface)`.

| Screen | Owner | Contents | Calls |
| --- | --- | --- | --- |
| Main Menu + Settings | Nu-Abdul Rehman | Championship, Quick Race (pick circuit, laps, preset), Algorithm Lab, Generate Track, Instructions, Settings (volumes, VFX quality, reduced motion, time scale, seed) | Scene navigation only |
| Track Explorer / Route Planner | Demidoga | Zoomable graph; pick source and destination by click; reachable set; unreachable warning; dead ends and cycles highlighted; alternative routes list; route comparison table (distance, time, fuel, difficulty, the five cost terms, total) across the 4 presets, plus a Custom preset with 5 weight sliders that re-plans live (Challenge 2); DP/greedy resource recommendation panel (embedded from MTH99910's module) | BFS, DFS, Dijkstra, A\*, routing, knapsack, greedy, refuel DP |
| Racing | MTH99910 | Track, 4 cars, HUD (lap, next checkpoint, fuel bar, nitro pips, race clock, position), live top-4 race positions, projected championship top-k panel (toggle), the event line, route overlay, recommendation prompt at service vertices, pause menu | Engine, scheduler, routing, top-k |
| Algorithm Lab | Nu-Abdul Rehman | Pick algorithm + input (current track, current race state, current standings, or a generated input); step / play / pause / speed / back; live counters; code panel showing pseudocode with the active line highlighted; Dijkstra and A\* side by side | Every algorithm via Tracer |
| Championship Dashboard | Nu-Abdul Rehman | Race result table; standings; sort-method switch (Merge / Quick / Heap) showing comparisons and time; a "rankings agree" check; top-k slider; per-racer stats; champion podium after the final race | Sorting, top-k, comparator |

**Player control model.** Cars always move along graph edges, so the player steers by choosing routes rather than physics driving.

- **Autopilot:** the car follows the current `RoutePlan` from the selected preset.
- **Intersection choice:** when approaching a vertex with more than one exit, the outgoing edges show as numbered arrows. Keys 1–4 or a click pick one. Any open edge can be taken. Passing a later checkpoint before the next one does not count it: the HUD shows "CP 4 MISSED · RETURN", and the lap completes only once every checkpoint has been visited in order (spec rule 4.2.3).
- **Space:** use nitro. **R:** accept a refuel at a station (amount pre-filled by the DP, adjustable with the arrow keys). **P:** cycle route presets. **Tab:** open the route planner overlay. **Esc:** pause.

**Race engine flow per tick** (MTH99910):

1. Pop every scheduler event with `trigger_time ≤ now`, in heap order. Apply each one through the effects resolver. Publish `ROAD_BLOCKED`, `OIL_SPILL` and so on to the bus.
2. If any applied event touched an edge on a racer's remaining route, or a station or pickup they plan to use, recompute that racer's route. Do this once per tick, after all events with the same time have been applied.
3. Move each racer: progress += speed × dt / edge length. On reaching a vertex, consume fuel for the edge, then handle the checkpoint, lap, pickup or station, then pick the next edge.
4. Check for insufficient fuel (stop, then recovery policy), finish, DNF and the time limit.
5. Append to the race log, then publish `TICK` with a snapshot for the renderer.

**Opponents** (`engine/opponents.py`) share one interface: `choose_next_edge(state)` and `want_refuel(state)`.

- **FixedRouteAI:** follows the stored main route; if blocked, takes the stored detour, otherwise waits. Refuels at the first eligible station when below 25%.
- **ShortcutAI:** takes any open, legal shortcut; when a shortcut closes, falls back to the main route. Refuels at the first eligible station when below 25%.
- **ShortestDistanceAI:** runs Dijkstra with a distance-only cost on every leg and recomputes on any change. Refuels at the nearest reachable station on its route when below 25%.

**Championship mode:** circuits are played in a fixed order (Harbor, Mountain, City, then optionally Generated). After each race the engine produces `RaceResult`s, `championship.py` updates the entries, and the dashboard sorts them with Merge Sort. The champion is declared after the last race. Each round runs Track Explorer (inspect the graph, compare routes, review resource recommendations) → Racing → Dashboard, matching spec section 2.2.

**Circuits** (Demidoga, hand-authored in JSON with a small helper script):

| Circuit | Topology | Purpose |
| --- | --- | --- |
| Harbor Loop | Oval with infield connectors; 12 checkpoints; 2 shortcuts across the harbour; 1 dead-end pier | Easy first race; clear shortcut trade-off |
| Mountain Pass | Long switchbacks, one-way descents, 2 dead-end lookouts, 12 checkpoints, 2 shortcuts (tunnel and ridge cut), oil-prone hairpins | Directed edges, dead ends, fuel pressure |
| City Grid | 6×5 grid with diagonals; 14 checkpoints; many equal-cost paths; 3 shortcuts; 2 dead-end alleys | Presets choose different routes; road-closure reroutes |
| Generated | Output of the generator with a fixed seed | Challenge 1 |

Every hand-made circuit must meet the spec minimums, and `track_validator` enforces them: at least 10 mandatory checkpoints, at least 2 shortcuts, multiple intersections, at least 1 cycle and 1 dead end, several difficulty levels, at least 1 fuel station, 1 nitro pickup and 1 obstacle, and multiple laps.

## VFX design

The game ships two themes with one shared identity: a monochrome world, a single signal-red accent, and condensed sports typography. Colour is reserved for what matters to the player: their car, their route, the next checkpoint and alerts. This follows the minimalist top-down racers and road games (Funselektor's *Absolute Drift* and *art of rally*, Dinosaur Polo Club's *Mini Motorways*). We borrow their principles, not their art: flat tonal shapes instead of outlines and glows, a one-accent palette, painted ground signage in place of icons, and a HUD made of typography rather than boxed panels. **Dark mode ("Night")** uses a charcoal world lit by street-lamp pools and car headlight beams. **Light mode ("Paper")** has regular grey roads on a warm off-white ground, with soft shadows and tonal parks and trees. Everything is drawn in code with pygame-ce; no licensed art. Owner: Nu-Abdul Rehman builds the theme system; each screen owner wires up their own triggers.

**Design rules**

1. One accent only: signal red (#FF4F2E dark, #E5402A light) for the player, their route, the next checkpoint, nitro and alerts. Everything else is a neutral tone.
2. Opponents are told apart by tone (light, mid, dark, outlined) plus a number tag, not by colour.
3. No boxes around HUD elements. Big condensed numbers sit in the corners; labels are small, uppercase and letter-spaced; thin rules separate rows.
4. Ground markings carry meaning: painted SHORTCUT and CLOSED text along roads, a painted speed limit on restricted roads, a FUEL bay, and a diamond for nitro.
5. Scenery is flat tonal shapes one or two steps from the ground colour, so it never competes with the roads.

**Typography:** Barlow Condensed (600/700) for numbers and labels, with tabular figures for timers. Inter (400/500) for small help text. Both are open-source Google Fonts; bundle the TTFs in `assets/fonts/` and credit them.

**Theme implementation.** `ui/theme.py` loads `config/themes/dark.json` and `config/themes/light.json`, which use the same token keys. Renderers read colours only via `theme["road.asphalt"]` and similar keys, never as literals. Switching theme rebuilds the cached static track surface and the text cache. The choice is saved in `settings.json`; dark is the default.

**Theme tokens** (`config/themes/dark.json`, `config/themes/light.json`)

| Token | Dark (Night) | Light (Paper) | Use |
| --- | --- | --- | --- |
| `bg.base` | #141518 | #EEECE7 | Map ground |
| `bg.infield` | #17181C | #E6E4DD | Area inside the loop |
| `bg.contour` | #1B1C20 | #E3E0D8 | Terrain contour lines |
| `bg.building` | #1D1F24, sparse windows #F5C46B at 50% | #F7F6F2, 6% black offset shadow | City blocks |
| `bg.tree` | not drawn | #C9D4BC, 6% shadow | Tree clusters |
| `bg.water` | #11171C, wave dashes #1C2830 | #D3E0E5, wave dashes #BFD0D7 | Harbour |
| `bg.lamp` | #F5C46B dot + 46 px radial pool at 16% | not drawn | Street lamps along roads |
| `road.asphalt` | #2A2C31 main, #25272B side | #A7A9AB main, #B6B8BA side (regular grey) | Road surface, flat, no outline |
| `road.paint` | #C7C5BF | #FFFFFF | Painted text, speed limits, gates, grid boxes |
| `road.kerb` | accent / #EDEBE6 | accent / #FFFFFF | Kerb stripes at corner apexes only |
| `accent` | #FF4F2E | #E5402A (text #D8391F) | Player, route, next checkpoint, nitro, alerts |
| `route` | accent, 2 px dotted | accent, 2 px dotted | Planned route |
| `blocked` | accent diagonal hatch at 55% + painted CLOSED | accent hatch at 50% + painted CLOSED | Closed road |
| `oil` | #0B0C0E | #3A3C40 at 85% | Oil spill blob |
| `racers` | player accent; AI #EDEBE6, #8A8C92, #4A4D55 outlined | player accent; AI #2B2D31, #7A7D83, #FFFFFF outlined | Cars, with number tags for AI |
| `car.light` | Headlight beam, #FFF3D6 at 32% fading to 0 | 12% black drop shadow | Car effect per mode |
| `text` / `text.muted` | #EDEBE6 / #8A8C92 | #1E1F22 / #6B6E73 | HUD |
| `hud.rule` | #25272B | #DAD7D0 | Dividers, empty gauge track |

**HUD layout** (both modes)

- **Top left:** position ("P1" at 68 px, "/4" muted), then LAP 2/3 and the active route preset.
- **Top centre:** the latest event as one uppercase line with an accent underline, which fades after 3 s.
- **Top right:** race time at 52 px in tabular figures, with the best lap below.
- **Right side:** live top-4 as a text list with thin dividers; the player row has an accent bar on the left.
- **Bottom left:** fuel as a number plus a thin 180 px bar (turns accent below 25%); nitro as three diamond pips.
- **Bottom right:** next checkpoint and its distance, the key hints and the Dark/Light switch.

**Decoration on roads and backgrounds** (both modes)

- **Roads:** flat grey with no edge outline; red and white kerbs only at corner apexes; a start line with painted grid boxes; checkpoint gates as thin painted lines across the road, with the number beside them (the next gate is in the accent colour with a ring); text painted along shortcuts and closed roads; a speed limit painted on the road; a cul-de-sac with a DEAD END marking; skid marks at sharp corners.
- **Backgrounds:** terrain contour lines, a tonal infield, flat building blocks, and a harbour drawn with short wave dashes. Night adds street lamps with warm light pools and occasional lit windows. Paper adds tree clusters and soft drop shadows.
- Decoration is drawn into the cached static surface, so it costs nothing per frame. Only headlight beams, the next-checkpoint ring and the wave dashes animate. The ring and waves stop with Reduced motion.

Mockups of both modes: [Smart Racing – Dark and Light Mode Look](https://claude.ai/artifact/FQbscvDf2azyGwgPJf13cJ).

Colour is never the only cue. AI cars carry number tags. Closed roads get a hatch pattern plus painted CLOSED text; restricted roads get a painted limit; shortcuts get painted text. With one accent and tonal greys, the game stays readable for colour-blind players. Check every text token against its background for at least 4.5:1 contrast, and every map mark for at least 3:1.

**Render layers** (drawn back to front)

1. Ground, contour lines, tonal infield and water, pre-rendered once per circuit and theme.
2. Static roads, corner kerbs, painted markings, buildings, trees (Paper) and lamps (Night). These go on a cached surface, rebuilt only when a road status changes or the theme switches.
3. Dynamic road state: route dots, closed-road hatch, oil blobs, the next-checkpoint ring.
4. Ground effects: skid marks, plus lamp light pools in Night.
5. Car drop shadows (Paper) or headlight beams (Night), then the cars.
6. Particles: tyre dust, nitro streaks, sparks, confetti.
7. World labels: checkpoint numbers, AI number tags, intersection choice arrows.
8. HUD and the event line (screen space).
9. Screen effects: a brief accent flash, fades between scenes.

**Systems to build** (`fx/`)

- `tween.py`: easing functions (linear, out-cubic, out-back, in-out-sine) and `Tween(target, attr, to, duration, ease)` objects, updated every frame.
- `particles.py`: a pooled particle system with a hard cap (1,500 on High, 400 on Low). `Emitter` presets are loaded from `config/vfx.json` with fields `rate, burst, lifetime, speed, spread, drag, size_start, size_end, shape, color_token, alpha_start, alpha_end`. Particles are flat shapes (rectangles, short lines, diamonds), alpha-blended with no additive glow. Colours are token names, so effects switch with the theme.
- `vfx.py` (`VFXDirector`): subscribes to the bus and maps `GameEvent → effect`. It holds no game logic.
- `camera.py`: follows the player with smoothing (lerp factor 0.12) and looks ahead about 120 px in the direction of travel. Zoom range is 0.5× to 2×. Screen shake uses a trauma model (offset = max × trauma² × noise, decaying by 1.5 per second), kept small in this style.
- Quality settings: High / Low, plus Reduced motion (turns off shake, flashes, pulses and wave animation).

**Effect catalogue**

| Trigger (bus event) | Visual (both themes; colours are tokens) | Duration |
| --- | --- | --- |
| Car moving | Night: headlight beam ahead of every car. Paper: soft drop shadow. Both: skid marks where the heading changes by more than 35° at a vertex, fading over 6 s | Continuous |
| `NITRO_START` | Short accent flame wedge and three accent speed streaks behind the car; camera zooms out 6%; HUD nitro label shows an accent countdown | 4 s |
| `NITRO_PICKUP` | Painted diamond on the road empties; one HUD pip fills with a 0.2 s scale pop | 0.4 s |
| `CHECKPOINT_PASSED` | Gate line turns from accent to neutral as its ring contracts into it; the next gate starts its ring pulse; HUD "NEXT" updates | 0.4 s |
| `LAP_COMPLETE` | "LAP 2/3" in the centre at 96 px, then a fade; the start line flashes white once | 1.2 s |
| `ROAD_BLOCKED` | Hatch wipes along the edge from one end to the other; painted CLOSED fades in; event line appears at the top with an accent underline; light shake (0.15) if the edge is on screen | 0.6 s, then persistent |
| `ROAD_CLEARED` | Hatch wipes off in reverse; CLOSED fades out | 0.5 s |
| `REROUTE` | Old route dots fade out; new route dots appear from the car forward; event line shows the time cost ("+2.4S") | 0.6 s |
| `SHORTCUT_OPEN` / `CLOSE` | Painted SHORTCUT text fades in; on close, the shortcut gets the hatch | 0.4 s |
| `OIL_SPILL` | Flat dark blob scales in; cars crossing it wobble ±3° and leave short dark smears | About 20 s, fades at expiry |
| `SPEED_RESTRICTION` | Painted limit number and two bar lines appear on the road; the number pulses gently at 1 Hz | About 15 s |
| `STATION_ON` / `OFF` | FUEL bay paint goes to full opacity, or to 30% with a strike line | 0.3 s |
| `REFUEL_START` / `END` | Car snaps into the bay; HUD fuel bar fills; small tick marks rise beside the car | Stop time (3 s) |
| `FUEL_LOW` (below 25%) | HUD fuel number and bar turn accent; the number blinks at 1 Hz | Until refuelled |
| `OUT_OF_FUEL` / `DNF` | Car fades to 40%; a small grey puff; a "DNF" tag replaces its number tag | 1 s |
| `RACE_FINISH` | Chequered strip wipes across the screen; finishing position appears above each car | 1.2 s |
| `CHAMPION` | Dashboard podium blocks rise in neutral tones, the winner's in accent; confetti of small neutral and accent rectangles | 3 s |

**Algorithm Lab visuals** (built from the same graph renderer)

- Node states are shown by shape and tone, not hue: unvisited = small `road.asphalt` dot; in frontier (queue, stack or heap) = hollow ring in `text`; current = large filled `text` dot; visited = filled `text.muted`; finalized = filled `text` with a tick. The final path is drawn in `accent` with dots travelling along it.
- Relaxed edges flash in `text` for 0.25 s and show the new tentative distance in Barlow Condensed. A\* nodes show `g`, `h` and `f` labels.
- The heap panel shows both the array and the tree; sift-up and sift-down animate as swaps.
- The DP table is a monochrome heatmap (from `bg.base` to `text.muted` by value) whose cells fill in order. The chosen cells and the reconstruction arrows are in `accent`.
- Sorting runs as neutral bars (or leaderboard rows): the compared pair is outlined, swaps flash `accent`, merge writes in `text`, the pivot is underlined.
- MST: accepted edges become solid road grey; rejected edges flash the hatch. Backtracking: a dashed ghost placement appears, then an `accent` X with the name of the pruning rule that rejected it.

**UI motion:** scenes cross-fade over 0.25 s. Buttons are text with an underline that grows on hover, with no glow or fill. Leaderboard rows slide to their new rank (0.4 s, out-back easing). Numbers count up when they change. The event line slides down 8 px as it appears and fades after 3 s.

**Performance budget:** 60 FPS at 1280×720 with 4 cars and 1,500 particles. Achieve it with a cached static track surface per theme, `convert_alpha()` on all surfaces, car, beam and shadow sprites pre-rotated at 72 angles, and cached text surfaces for static labels. A theme switch rebuilds these caches once. Rendering is never inside experiment timing.

## SFX design

Audio is event-driven from the same bus as the VFX, through `fx/sfx_director.py`. Sounds are short, clean synth effects that match the minimal look (soft attacks, few layers, no harsh distortion), generated by `tools/gen_sfx.py` with numpy (sine, square and saw oscillators, noise, ADSR envelopes, low-pass filtering) and written to `assets/sfx/*.wav`. Generating them avoids licensing questions and gives a consistent sound. CC0 packs (Kenney, OpenGameArt CC0) are an allowed fallback and must be listed in `CREDITS.md`. Owner: Nu-Abdul Rehman.

**Mixer setup** (`fx/audio.py`, `SoundManager`)

- `pygame.mixer.pre_init(44100, -16, 2, 512)`, then `mixer.set_num_channels(24)`.
- Reserved channels: 0–3 engine loops (one per car), 4–5 UI, 6–15 game events, 16–17 ambience, 18–23 Algorithm Lab ticks. Music plays on `mixer.music`.
- Volume buses: Master × {Music, SFX, UI}, controlled from Settings and saved to `settings.json`.
- Opponent sounds pan with stereo position, using `Channel.set_volume(left, right)` from the car's screen x. They fade with distance from the camera centre (silent beyond 900 px).
- **Ducking:** while a key announcement plays (lap, road blocked, final lap), music drops to 40% over 0.15 s and recovers over 0.6 s.
- **Spam control:** each sound has a cooldown and a maximum number of simultaneous instances in `config/sfx.json`. Each play randomizes volume by ±10%. Pygame cannot change pitch at runtime, so `gen_sfx.py` pre-renders 3 pitch variants of common sounds and one is picked at random.
- **Headless and CI:** `SDL_AUDIODRIVER=dummy`. `SoundManager` becomes a no-op if the mixer fails to initialize, so the game never crashes because there is no audio device.

**Engine sound.** Pygame cannot pitch-shift a loop in real time. So the tool renders 6 engine loops at rising RPM (idle to max), each 1 s and loop-seamless. Each car's channel crossfades between the two loops nearest its current speed band. Nitro adds a turbo-whine loop on top. The player's engine plays at 70%, opponents at 35% before distance attenuation.

**Sound catalogue**

| Trigger | Sound design | Channel group | Cooldown / max |
| --- | --- | --- | --- |
| Car moving | Crossfaded RPM loops by speed | Engine | Loop |
| `NITRO_START` | Ignition thump + rising whoosh (noise through a sweeping band-pass), then a turbo whine loop | Events + engine layer | 0.5 s / 1 per car |
| `NITRO_END` | Descending exhaust "pfff" | Events | 0.5 s |
| `NITRO_PICKUP` | Bright two-note arpeggio (E5→B5) with a shimmer tail | Events | 0.1 s / 2 |
| `CHECKPOINT_PASSED` | Short bell ping; pitch rises with checkpoint index within the lap | Events | 0.08 s / 3 |
| `LAP_COMPLETE` | Three-note fanfare + crowd swell; ducks music | Events | — |
| `FINAL_LAP` | Bell toll + synth riser | Events | — |
| `ROAD_BLOCKED` | Two-tone alarm blip + metal barrier clank (filtered noise burst); ducks music | Events | 0.3 s / 2 |
| `ROAD_CLEARED` | Soft rising chime | Events | 0.3 s |
| `REROUTE` | Quick GPS-style "recalculating" double beep | UI | 0.5 s |
| `SHORTCUT_OPEN` / `CLOSE` | Hydraulic gate hiss up / down | Events | 0.3 s |
| `OIL_SPILL` | Wet splat; tyre squeal when a car enters the oiled edge | Events | 0.4 s / 2 |
| `SPEED_RESTRICTION` | Low warning buzz | Events | 0.5 s |
| `REFUEL_START` / `END` | Nozzle clunk, liquid pour loop, cap click | Events | — |
| `FUEL_LOW` | Soft repeating dashboard beep every 2 s (player only) | UI | Loop until refuel |
| `OUT_OF_FUEL` / `DNF` | Engine sputter that dies out, then a low thud | Events | — |
| `RACE_START` countdown | 3 low beeps, then 1 high beep | UI | — |
| `RACE_FINISH` | Chequered fanfare; crowd cheer if the player is in the top 3 | Events | — |
| `CHAMPION` | Victory stinger + applause | Events | — |
| UI hover / click / back | Soft tick / click / reverse tick | UI | 0.03 s |
| Lab step | Soft tick; pitch rises with progress. Visiting gives a high tick, relaxing a mid tick, swapping a low tick, finding the result a chime | Lab | 0.02 s / 4 |

**Music.** Three short loops: menu (calm synth pad, 90 BPM), race (driving 120 BPM bass arpeggio), dashboard (relaxed outro). Each is a 30–60 s loop. They can be generated by the same tool or taken from CC0 sources. Tracks cross-fade on scene change over 0.8 s.

## Build phases and task backlog

Work runs in six phases. A task can start once the tasks it depends on are merged. Each row becomes one GitHub issue and one agent session. The task ID is used as the branch name (for example `m1/T1.3-dijkstra-astar`).

**Phase 0: Foundations** (all three; nothing else starts until this merges)

| ID | Owner | Task | Depends on | Done when |
| --- | --- | --- | --- | --- |
| T0.1 | Nu-Abdul Rehman | Repo skeleton, `requirements.txt`, ruff config, pytest + CI workflow, `CLAUDE.md` + `AGENTS.md`, import-layer test | — | CI is green on an empty test suite |
| T0.2 | Demidoga | `core/graph.py`, `core/models.py`, `core/track_io.py` + JSON schema, one tiny test track | T0.1 | Load, neighbour iteration, block/unblock and activate/deactivate are unit-tested |
| T0.3 | MTH99910 | `engine/bus.py` (GameEvent enum + pub/sub), `core/rules.py` + `rules.json`, engine API stubs | T0.1 | Subscribers receive events in publish order |
| T0.4 | Nu-Abdul Rehman | `core/instrumentation.py` (Counters, Tracer, TraceStep), `core/comparator.py` | T0.1 | Tracer no-op cost is under 5% in a micro-benchmark |

**Phase 1: Headless algorithms** (run in parallel)

| ID | Owner | Task | Depends on | Done when |
| --- | --- | --- | --- | --- |
| T1.1 | Demidoga | BFS, DFS, components, cycle, dead ends, bounded paths, bridges | T0.2, T0.4 | Graph test matrix passes (single-vertex, disconnected, cyclic, branching, dead-end, directed) |
| T1.2 | Demidoga | `core/cost.py`: normalization, presets, A\* ratio `k` | T0.2 | Cost terms sum to the total; `k` is a lower bound on every edge (property test) |
| T1.3 | Demidoga | Dijkstra, A\* (on MinHeap), `routing.py` leg planner + comparison | T1.2, T2.1 | Matches a brute-force oracle on 500 random graphs; A\* cost equals Dijkstra cost |
| T2.1 | MTH99910 | `heap.py` MinHeap with key function, counters, lazy cancel, heapify | T0.4 | Property test against sorting the same keys; tie order is deterministic |
| T2.2 | MTH99910 | 0/1 Knapsack DP + reconstruction, greedy, brute-force oracle | T0.4 | DP equals brute force for n ≤ 15; spec example gives 30 for greedy vs 48 for DP; 2 team-made counterexamples |
| T2.3 | MTH99910 | Refuelling DP | T0.3 | Matches brute force on small routes; infeasible routes reported, never crash |
| T3.1 | Nu-Abdul Rehman | Merge, Quick (3-way), Heap Sort; top-k (both variants) | T0.4, T2.1 | All agree with each other and with an oracle on random, sorted, reverse, duplicate-heavy, empty and singleton inputs; racer-id tie case covered |
| T1.4 | Demidoga | Prim MST, backtracking placement, generator, validator | T1.1, T2.1 | 50 seeds produce valid tracks or documented rejections; at least one rejection demo saved |

**Phase 2: Content and engine**

| ID | Owner | Task | Depends on | Done when |
| --- | --- | --- | --- | --- |
| T1.5 | Demidoga | Author Harbor, Mountain and City circuits + opponent routes + event scripts | T1.1, T1.4 (validator) | All 3 pass the validator; on City Grid, Speed and Safety presets choose different routes |
| T2.4 | MTH99910 | Effects resolver + EventScheduler (apply, expire, cancel, validate target) | T2.1, T0.3 | Overlapping-effects tests pass; simultaneous events apply in heap order before one reroute |
| T2.5 | MTH99910 | RaceEngine: motion, fuel, nitro, checkpoints, laps, finish, DNF, time limit, recovery, race log | T2.4, T1.3 | A headless 3-lap race completes; same seed gives an identical log hash twice |
| T2.6 | MTH99910 | Three opponent strategies + resource planner hook | T2.5, T2.2, T2.3 | Each AI's integration test: blocked-road response and refuel threshold |
| T3.2 | Nu-Abdul Rehman | `championship.py`: points, bonus, entries, standings via sorts | T3.1, T2.5 | Full championship runs headless; standings agree across all three sorts |

**Phase 3: Screens**

| ID | Owner | Task | Depends on | Done when |
| --- | --- | --- | --- | --- |
| T3.3 | Nu-Abdul Rehman | App shell, scene stack, theme, widgets, camera, `track_renderer` | T0.2 | Any track renders, with pan and zoom at 60 FPS |
| T3.4 | Nu-Abdul Rehman | Main Menu + Settings + Instructions | T3.3 | Every menu path reaches its screen and back |
| T1.6 | Demidoga | Track Explorer / Route Planner screen | T3.3, T1.3, T2.2 | Every Explorer feature in the Screens table works on all 3 circuits |
| T2.7 | MTH99910 | Racing screen, HUD, player controller, pause | T3.3, T2.6 | A full race is playable with keyboard and mouse |
| T3.5 | Nu-Abdul Rehman | Algorithm Lab (trace player, counters, pseudocode panel) | T3.3, all Phase 1 | All 12 algorithms step forward and back on live data |
| T3.6 | Nu-Abdul Rehman | Championship Dashboard | T3.2, T3.3 | Sort switch, agreement check, top-k slider, podium |

**Phase 4: VFX and SFX**

| ID | Owner | Task | Depends on | Done when |
| --- | --- | --- | --- | --- |
| T4.1 | Nu-Abdul Rehman | `tween.py`, `particles.py`, `vfx.py` director, camera shake | T3.3, T0.3 | Effect catalogue triggers from bus events in a debug scene |
| T4.2 | Nu-Abdul Rehman | `tools/gen_sfx.py`, `audio.py`, `sfx_director.py`, music | T0.3 | Every catalogue sound plays; dummy driver works in CI |
| T4.3 | Each screen owner | Wire effects and sounds into their own screen; Lab visuals | T4.1, T4.2 | Racing stays at 60 FPS with all effects on High |

**Phase 5: Experiments, report, release**

| ID | Owner | Task | Depends on | Done when |
| --- | --- | --- | --- | --- |
| T5.0 | Nu-Abdul Rehman | `experiments/harness.py` + `gen_inputs.py` | T0.4 | Produces raw CSV with environment metadata |
| T5.1 | Demidoga | Experiments 1 and 2 | T5.0, T1.3 | CSVs + charts + written interpretation |
| T5.2 | MTH99910 | Experiments 3 and 4 | T5.0, T2.4 | Same |
| T5.3 | Nu-Abdul Rehman | Experiment 5 + Challenge 3 analysis | T5.0, T3.1 | Same |
| T5.4 | All | Report sections (see Roles table) | Their experiments | Merged `report.md` exported to PDF |
| T5.5 | Nu-Abdul Rehman | README, CREDITS, optional pyinstaller build, `make_zip.py` | Everything | A clean-machine install-and-run test passes; ZIP named correctly |

## GitHub and Claude Code agent workflow

Use one private repo, `smart-racing`, with all three members as collaborators. `main` is protected: merges go through a PR only, CI must pass, and one approving review is required.

**Branches and issues**

- Branch names: `m1/` for Demidoga, `m2/` for MTH99910, `m3/` for Nu-Abdul Rehman, followed by the task ID and a slug.
- Each backlog row becomes an issue with labels `owner:m1|m2|m3`, `phase:0–5` and `area:core|algo|engine|ui|fx|exp|report`. Use one milestone per phase.
- Issue template sections: Goal, Files to create or change, Interface (signatures), Acceptance criteria, Tests to add, Out of scope.
- Use small PRs, one task each. Squash-merge. Commit style: `T1.3: add A* with consistent heuristic`.

**Running agents**

- Each member runs Claude Code in their own clone or git worktree, one task at a time. Give the agent the issue text as its prompt, plus: "Read CLAUDE.md and the relevant section of docs/PLAN.md first. Write tests first. Run `pytest` and `ruff check` before finishing."
- Each member keeps a local copy of this plan as `docs/PLAN.md`. Like `.claude/`, it is listed in `.git/info/exclude` and never committed. `CLAUDE.md` and `AGENTS.md` are committed; they are the only files allowed to mention agents. This doc stays the source of truth.
- When contracts change, the contract owner updates this plan and the affected code interfaces in the same PR; everyone then refreshes their local copy.
- The member, not the agent, reviews the diff and must be able to explain every algorithm line in the viva. Docstrings stay within 2 lines: purpose, then complexity. Agents never name themselves in code, commits, PRs or docs, and every push, PR and review goes out under the member's own GitHub account (CLAUDE.md / AGENTS.md, sections 2 and 3).

**`CLAUDE.md` contents** (committed at the repository root together with AGENTS.md; the full rules, including code format and GitHub authorship, are in those two files)

1. Project summary and the layer rule: `core` ← `algorithms` ← `engine` ← `ui`/`fx`, with no pygame below `ui`.
2. Banned in `src/srace/algorithms/`: `heapq`, `sorted`, `.sort`, `bisect`, `networkx`, `functools.cmp_to_key`. Use `algorithms.heap.MinHeap` and `algorithms.sorting`.
3. Every algorithm takes `counters=None, tracer=None` and emits the standard TraceStep kinds.
4. Determinism: never use the module-level `random`; pass `rng: random.Random`. No iteration over sets where order affects output; sort by id using our own sort, or keep lists.
5. Read constants from `rules.json` and `cost_presets.json`, never hard-code them.
6. Python 3.11, type hints everywhere, dataclasses with `slots=True`, ruff format.
7. Commands: `python main.py`, `python main.py --headless --track city --seed 7`, `pytest -q`, `python -m experiments.run_all`.
8. Tests: mirror the module path; use property tests (hypothesis) for algorithms against oracles; set the SDL dummy drivers in `tests/conftest.py`.

**CI** (`.github/workflows/ci.yml`): on push and PR, run on Ubuntu with Python 3.11. Install requirements, run `ruff check`, `ruff format --check`, `pytest -q` with `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`, then a headless smoke race on each circuit.

## Testing and experiments

Correctness tests and timing runs are kept separate. `tests/` proves the algorithms are right; `experiments/` measures them, using inputs that have already been checked.

**Test coverage** (spec section 9.1, mapped to files)

| Area | File(s) | Cases |
| --- | --- | --- |
| Graph | `test_graph.py`, `test_traversal.py` | Single vertex, disconnected, cyclic, branching, dead end, directed vs undirected, BFS gives the minimum edge count (S–T vs S–A–B–T example), unreachable target returns cleanly |
| Routing | `test_shortest_path.py`, `test_routing.py` | source = target, unreachable, blocked edge, equal-cost paths, zero-weight edges, long routes, immediate recalculation after a change mid-race; checkpoint order never skipped; Dijkstra and A\* match a Bellman-Ford oracle |
| Resources | `test_knapsack.py`, `test_refuel.py`, `test_resources.py` | Insufficient fuel, full tank, unavailable station, capacity limit, zero-cost pickup, infeasible plan; DP equals brute force |
| Events | `test_heap.py`, `test_scheduler.py`, `test_effects.py` | Simultaneous events, priority and sequence ties, cancellation, expiry, missing target, overlapping oil + restriction on one edge |
| Sorting | `test_sorting.py`, `test_topk.py`, `test_comparator.py` | Empty, singleton, random, sorted, reverse, duplicate-heavy; all sorts agree; top-k equals the prefix of a full sort; racer-id final tie-breaker |
| Integration | `test_race_integration.py`, `test_championship.py` | Full 3-lap race, ordered checkpoints, DNF by fuel, road closure and reroute, determinism (log hash), full championship standings |
| Generator | `test_generator.py` | Valid seeds pass; a crafted bad candidate is rejected with the expected reason |

**Benchmark harness** (`experiments/harness.py`)

- Timer: `time.perf_counter_ns`. 1 warm-up run, then 7 timed runs per configuration. Report mean, median and standard deviation.
- `gc.disable()` during timed runs. No tracer, file I/O, rendering or artificial delay inside the timed region. Counters are collected in a separate, untimed run so they don't distort timing.
- Inputs come from `gen_inputs.py` with fixed seeds and are saved alongside the results.
- Every CSV row records: experiment, algorithm, n, m or k, input kind, run index, ns, counters, Python version, CPU, OS, and whether initialization is included.
- `plot.py` draws log-log or linear charts with a theoretical-curve overlay (for example, time / (V+E)).

| Experiment | Owner | Independent variables | Measured | Must show |
| --- | --- | --- | --- | --- |
| 1 BFS/DFS | Demidoga | V = 100 to 20,000; average degree 2, 4 or 8 | ns, visited vertices, examined edges | Linear growth in V+E; BFS min-edge and DFS cycle/component checks |
| 2 Dijkstra/A\* | Demidoga | 3 circuits + grid and geometric graphs, V = 100 to 10,000 | ns, expanded, relaxed, heap ops, path cost | Equal costs; cases where A\* expands fewer, equal and more vertices |
| 3 DP/Greedy | MTH99910 | n = 5 to 200 items, B = 50 to 5,000 | Benefit, items, ns, DP states | Spec example + 2 greedy-worse cases; DP equals brute force for n ≤ 20; pseudo-polynomial growth in B |
| 4 Event PQ | MTH99910 | 10² to 10⁵ events; 0–50% cancelled; tie-heavy sets; temporary effects with their expiry events | Push/pop ns, sift swaps, comparisons | Order equals sorting by (time, priority, seq); log n growth per operation |
| 5 Sorting/top-k | Nu-Abdul Rehman | n = 10 to 100,000; random, sorted, reverse, duplicate-heavy; k = 1, 10, n/2, n−1 | ns, comparisons, swaps | All rankings identical; quick-sort behaviour on duplicates with 3-way partitioning; top-k wins when k is much smaller than n |

Each experiment write-up follows the required format: objective, environment, input generation, sizes, procedure, metrics, table or chart, interpretation, limitations, conclusion. Theoretical complexity is stated separately from measured results.

## Report, deliverables and viva

The report is written in `report/report.md`, one file per section, merged and exported to PDF with pandoc or Typst. Charts come straight from `experiments/results/charts/`.

| Report section (spec 9.2) | Writer |
| --- | --- |
| 1 Title page, 2 Introduction | Nu-Abdul Rehman |
| 3 Architecture and game flow | Nu-Abdul Rehman |
| 4 Graph and data models, cost normalization, rules | Demidoga (model, cost), MTH99910 (rules) |
| 5 Algorithm design: pseudocode, correctness, complexity | Each algorithm's owner |
| 6 Integration: where each algorithm runs in gameplay | MTH99910 |
| 7 Testing | Nu-Abdul Rehman (collates each owner's tables) |
| 8 Experiments | Each experiment's owner |
| 9 Limitations, advanced challenges, future work | Demidoga (Challenges 1, 2), Nu-Abdul Rehman (Challenge 3) |
| 10 Conclusion, references, acknowledgements | Nu-Abdul Rehman |

**The report must also state** (each is asked for in the spec):

- Title page with every member's registration number and the section.
- Cost normalization reference values, the preset weights and the rationale for them; the limitation of folding several objectives into one weighted scalar (Challenge 2).
- Why adjacency lists (O(V+E)) were chosen over an adjacency matrix (O(V²)).
- Which items are algorithms and which are supporting data structures (the heap is the latter).
- The lazy-deletion trade-off: simple, but cancelled entries use memory until popped.
- That the A\* heuristic is consistent, so closed vertices are never reopened.
- The DP fuel unit and its effect on state-space size; the knapsack scalar cost and why it is defensible.
- Backtracking's exponential worst case, each pruning rule, and why it is safe.
- How overlapping temporary effects combine, and the recovery policy for every racer.
- How k relative to n affects top-k versus full sorting (Challenge 3).

**Title page placeholders** (replace before submission):

| Member | Name | Roll No. |
| --- | --- | --- |
| Member 1 | Demidoga | 24I-XXXX |
| Member 2 | MTH99910 | 24I-YYYY |
| Member 3 | Nu-Abdul Rehman | 24I-ZZZZ |

Section: `[SECTION]`. The same roll numbers and section go into the ZIP name, `24I-XXXX_24I-YYYY_24I-ZZZZ_[SECTION].zip`, which `tools/make_zip.py` reads from `config/team.json`.

**Final deliverables checklist**

- [ ] Game runs from a clean environment: `pip install -r requirements.txt && python main.py`
- [ ] Optional pyinstaller build tested on a machine without Python
- [ ] All 5 screens reachable; 3 circuits + generated circuit; 1 player + 3 AIs
- [ ] All 12 algorithms used in gameplay and steppable in the Lab, from the same functions
- [ ] Preset demo: City Grid shows different routes under Speed and Safety
- [ ] Road closure reroutes mid-race without a restart
- [ ] DP/greedy recommendation shown, and it is feasible when followed in a race
- [ ] Generator rejection demo with reasons
- [ ] Live top-k leaderboard during the race
- [ ] `tests/` green; CI badge in the README
- [ ] Raw CSVs, charts and input seeds for all 5 experiments
- [ ] `README.md`: install, run, controls, tests, experiments, folder map
- [ ] `assets/CREDITS.md` lists every third-party library and asset
- [ ] `report/report.pdf`
- [ ] ZIP built by `tools/make_zip.py` named from `config/team.json` (`24I-XXXX_24I-YYYY_24I-ZZZZ_[SECTION].zip` until the real roll numbers are filled in), checked for missing files, corruption and malware, opened and run once from the extracted copy

**Viva preparation.** The spec says every member must understand the whole implementation.

- Each member prepares a one-page cheat sheet for their algorithms: invariant, recurrence or loop structure, complexity, and the edge case most likely to be asked about.
- Run a mock viva: each member explains a teammate's algorithm and answers questions on it.
- Likely questions: why BFS isn't weighted-optimal; why the A\* heuristic is admissible and consistent; why greedy fails on 0/1 knapsack; why the DP is pseudo-polynomial; lazy deletion trade-offs; why an MST alone isn't a playable track; why Heap Sort isn't stable and why that doesn't matter under a total order.
