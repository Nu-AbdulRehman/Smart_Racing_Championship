# Smart Racing Championship

**Design and Analysis of Algorithms: course project report**

| Name | Roll No. |
| --- | --- |
| Asad Ahmed | 24I-3057 |
| M. Tahir Habib | 24I-3087 |
| M. Abdul Rehman | 24I-3001 |

Section: B

---

## 2. Introduction

Smart Racing Championship is a 2D top-down racing game written in Python 3.11 with pygame-ce. Cars do not steer with physics. They drive along the roads of a graph, so every decision in a race is an algorithmic one: which road to take, when to refuel, which pickups to carry, how to react when a road closes, and who leads the championship.

Twelve algorithms drive the game:

| Area | Algorithms | Where they run |
| --- | --- | --- |
| Traversal | BFS, DFS | Reachability, cycles, dead ends, bridges, track validation |
| Shortest paths | Dijkstra, A* | Route planning and rerouting for the player and the opponents |
| Resources | DP (0/1 knapsack, refuelling), Greedy | Pickup choice, refuel stops, the greedy comparison |
| Generation | Prim (MST), Backtracking | The procedural track generator and item placement |
| Events | Min-heap priority queue | The race event scheduler, Dijkstra, A*, Prim, top-k |
| Ranking | Merge Sort, Quick Sort, Heap Sort | Championship standings and the dashboard sort switch |

Each algorithm is written by hand once, in `src/srace/algorithms/`. The game, the Algorithm Lab, the tests and the experiments all call the same function. No library shortcut (`heapq`, `sorted()`, `list.sort()`, `bisect`, `networkx`) is used inside that package. A test scans its imports and calls to enforce this.

The min-heap is a supporting data structure rather than an algorithm in its own right. It is listed because the event scheduler, Dijkstra, A*, Prim, Heap Sort and top-k all depend on it.

**Goals.** The project has three aims:

1. Use every algorithm for a real gameplay decision, not as a demo beside the game.
2. Make each algorithm visible. The Algorithm Lab replays the exact steps a function took on the current circuit, with live counters and the matching pseudocode line.
3. Measure each algorithm against its stated complexity, with a shared benchmark harness and seeded inputs.

**Report outline.** Section 3 describes the architecture and the game flow. Section 4 covers the graph model, the cost function and the rules. Section 5 gives each algorithm's pseudocode, correctness argument and complexity. Section 6 shows where each one runs during play. Sections 7 and 8 cover testing and experiments. Section 9 discusses the advanced challenges and limitations, and section 10 concludes.

## 3. Architecture and game flow

### 3.1 Layers

The code is split into four layers. Imports only go one way:

```
core  <-  algorithms  <-  engine  <-  ui / fx
```

| Layer | Contents | May import |
| --- | --- | --- |
| `core/` | Graph, track loading, cost model, rules, comparator, instrumentation | Standard library |
| `algorithms/` | The twelve algorithms and the min-heap | `core`, standard library |
| `engine/` | Race state, event bus, scheduler, effects, opponents, championship | `core`, `algorithms`, standard library |
| `ui/`, `fx/` | Scenes, widgets, camera, track renderer, visual and sound effects | Everything below, pygame-ce, numpy (`fx/` only) |

The three lower layers never import pygame, so every race can run headless for tests, replays and timing. `tests/test_import_layers.py` parses every source file and fails the build if a lower layer imports a higher one, imports pygame, or uses a banned library shortcut inside `algorithms/`.

Every game constant is read from JSON: `config/rules.json` (race rules), `config/cost_presets.json` (route presets), `config/themes/*.json` (colours), `config/ui.json` (layout and the Lab), `config/vfx.json` and `config/sfx.json` (effects). No number or colour is written into the code.

### 3.2 Runtime loop

`ui/app.py` keeps a stack of scenes. Each scene has the hooks `enter`, `exit`, `handle_event`, `update(dt)`, `step(dt)` and `draw(surface)`. Each frame:

1. Window events go to the top scene.
2. `update(dt)` runs once with real seconds, for animation and input.
3. A fixed-step accumulator calls `step()` at 60 Hz of simulated time, multiplied by the time scale (1×, 2×, 4× or paused). The catch-up is capped, so a long stall never freezes the window.
4. The scene draws, then a short fade covers any scene change.

The fixed step makes a race independent of the frame rate, so the same seed gives the same race on any machine.

### 3.3 Events

The engine never calls the screens. It publishes `GameEvent`s (road blocked, oil spill, checkpoint, lap, refuel, nitro, finish) on an event bus. The HUD, `VFXDirector` and `SFXDirector` subscribe to the bus. Drawing reads the state but never changes it, so effects can be turned down or off without changing a race result.

### 3.4 Instrumentation and the Algorithm Lab

Every algorithm takes two optional arguments, `counters` and `tracer`. With a tracer, each step appends a `TraceStep(kind, payload, counters)`, where `kind` is one of `visit`, `enqueue`, `relax`, `heap_push`, `heap_pop`, `dp_cell`, `compare` or `swap`. When both are absent, a function checks one boolean per step, which costs under 5% (a test checks this).

The Algorithm Lab runs the real function once on the chosen circuit with a tracer. To show step *i*, it rebuilds the view from the first *i* trace steps. Because the view is rebuilt from the trace, stepping backwards is exact, and the Lab can never drift from what the algorithm actually did. The final replay state is tested against the function's real result for every algorithm on every circuit.

### 3.5 Screens and game flow

| Screen | Purpose |
| --- | --- |
| Main Menu, Quick Race, Settings, Instructions | Navigation; circuit, laps, preset and seed; volumes, effects quality, reduced motion, time scale, theme |
| Track Explorer / Route Planner | Inspect the graph, reachability, dead ends and cycles; compare routes across presets |
| Racing | One player and three computer opponents; HUD, route overlay, events, refuel and nitro |
| Algorithm Lab | Step, play or rewind any algorithm on the current circuit or a seeded input |
| Championship Dashboard | Race results, standings, sort-method switch, top-k, champion podium |

A championship plays the circuits in a fixed order. Each round goes Track Explorer → Racing → Dashboard. After the last race the dashboard declares the champion.

The game has two themes, Night and Paper, with the same token names. There is one accent colour (signal red), and colour is never the only cue: vertex states in the Lab, for example, also differ in shape (dot, ring, large dot, tick).

## 4. Graph model and cost normalization

### 4.1 Graph model

A circuit is a graph of vertices (junctions, checkpoints, fuel stations, nitro pickups, dead ends, start) and edges (roads). It lives in `src/srace/core/graph.py`.

- **Vertex**: `id, x, y, type, checkpoint_order, active`. `active` lets a race event switch a fuel station or nitro pickup on and off.
- **Edge**: `id, u, v, distance, base_time, fuel_cost, difficulty (1–5), status, is_shortcut, directed, polyline, obstacle_penalty`. An undirected road can be driven both ways; a one-way road only from `u` to `v`. `obstacle_penalty` (0 to 1) is a permanent obstacle placed by the track file or the generator.
- **Graph**: `vertices` and `edges` are stored by id. `adj[v]` lists the edges that leave v, and `radj[v]` the edges that arrive at it. An undirected road appears at both ends. `neighbors(v)` skips Blocked edges unless asked not to.

**Start and finish.** Every circuit is a closed loop, so the start vertex is also the finish line. Each track file sets `lap_boundary_vertex` equal to `start_vertex`, and a lap counts when the car reaches that vertex after the last checkpoint. There is no separate Finish vertex. The `finish` vertex type exists in the code but no circuit uses it.

**Spec records and our names.** The records in spec section 3 map to `core/graph.py` and `core/models.py` as follows.

| Spec record | Spec field | Our field | Note |
| --- | --- | --- | --- |
| Vertex | id, x, y, type, checkpointOrder, active | `id`, `x`, `y`, `type`, `checkpoint_order`, `active` | |
| Edge | id, from, to | `id`, `u`, `v` | |
| Edge | distance, baseTime, fuelCost, difficulty | `distance`, `base_time`, `fuel_cost`, `difficulty` | |
| Edge | status, isShortcut, directed | `status` (Open, Restricted, Blocked), `is_shortcut`, `directed` | Extra: `polyline`, `obstacle_penalty` |
| Racer | id, name, isHuman | `racer_id`, `name`, `is_player` | |
| Racer | strategyType | none | The strategy is the driver object paired with the racer (`engine/headless.py`, `engine/opponents.py`) |
| Racer | currentVertex, fuel, nitroCharges | `current_vertex`, `fuel`, `nitro_charges` | |
| Racer | lap, nextCheckpoint | `laps_done`, `checkpoints_done` | The next checkpoint follows from `checkpoints_done` (`engine/progress.next_target`) |
| Racer | totalTime | `total_time` | |
| RaceResult | raceId, racerId | `circuit`, `racer_id` | The circuit name identifies the race; a championship plays each circuit once |
| RaceResult | finishPosition, finishTime, fastestLap | `position`, `finish_time`, `fastest_lap` | `finish_time` is empty for a car that did not finish |
| RaceResult | bonusPoints, pointsAwarded | `points` | The fastest-lap bonus is added into `points`; there is no separate bonus field |
| ChampionshipEntry | racerId, totalPoints, wins | `racer_id`, `points`, `wins` | |
| ChampionshipEntry | sumOfFinishPositions, bestFastestLap | `position_sum`, `fastest_lap` | Extra: `name`, `races` |
| Event | eventId, type, triggerTime, priority | `event_id`, `kind`, `trigger_time`, `priority` | |
| Event | insertionSequence, targetEdgeOrVertex | `insertion_sequence`, `target` | `kind` says whether `target` is an edge or a vertex |
| Event | duration, cancelled | `duration`, `is_cancelled` | Extra: `value`, `is_expiry` |

RaceResult also stores `laps_done`, `checkpoints_done` and `is_dnf`, which rank the cars that did not finish (section 4.4).

**Why adjacency lists.** Our circuits are sparse: no junction has more than 6 roads (4 on the generated circuit), so E is O(V). Adjacency lists use O(V + E) memory, and visiting a vertex's roads costs its degree. That is what makes BFS and DFS O(V + E) and Dijkstra O((V + E) log V). An adjacency matrix would need O(V²) memory, and scanning one row costs O(V). On a 10,000-vertex test graph that is 10⁸ cells to describe about 20,000 roads.

**Dynamic changes.** The graph is built once when a track loads and never rebuilt during a race. Events only flip `status` or `active`, or push effects onto an edge. `graph.effective(edge)` returns the edge's state after effects (blocked, difficulty, speed cap, oil). The engine installs the effect resolver there.

**Loading.** `core/track_io.py` checks every field and its type. It rounds fuel costs to whole units, so the refuel DP works in integers. It rejects any road shorter than the straight line between its ends, because that would break the A* heuristic (section 5.4).

### 4.2 Route cost

Every planner minimizes the same edge cost:

cost(e) = w_d · D/D_ref + w_t · T_eff/T_ref + w_f · F_eff/F_ref + w_r · (diff_eff − 1)/4 + w_o · O(e)

- T_eff = distance / min(normal speed, any active speed cap).
- F_eff = fuel × (1 + 0.1 × (difficulty − 1)).
- O(e) = static obstacle penalty, plus 0.5 while oil is down, capped at 1.

The planner panel shows the five weighted terms, and they always add up to the total. A property test checks this on random graphs.

**Normalization.** Raw distance is in pixels, time in seconds and fuel in units, so their sizes can't be added directly. Each one is divided by a reference value for its circuit: the 95th percentile of that attribute over the circuit's edges. That puts a typical edge's term between 0 and 1. A percentile is used rather than the maximum so that one long road doesn't squash every other value. Difficulty is already on a fixed 1–5 scale, and the obstacle term is already between 0 and 1.

| Circuit | D_ref | T_ref (s) | F_ref |
| --- | --- | --- | --- |
| Harbor Loop | 282.3 | 14.12 | 4 |
| Mountain Pass | 411.2 | 17.13 | 6 |
| City Grid | 281.2 | 14.06 | 2 |
| Generated (seed 4) | 221.3 | 10.03 | 6 |

**Presets** (`config/cost_presets.json`):

| Preset | w_d | w_t | w_f | w_r | w_o |
| --- | --- | --- | --- | --- | --- |
| Balanced | 0.20 | 0.25 | 0.20 | 0.20 | 0.15 |
| Speed | 0.10 | 0.60 | 0.05 | 0.15 | 0.10 |
| Economy | 0.15 | 0.10 | 0.60 | 0.10 | 0.05 |
| Safety | 0.10 | 0.10 | 0.10 | 0.40 | 0.30 |

Each preset's weights sum to 1, and each puts most of its weight on the goal it is named after. With these starting weights, City Grid already gives all four presets different laps, so the weights were frozen without further tuning. The difference between Speed and Safety is small but real. Both laps mostly follow the calm outer ring. Speed takes two blocks of the fast, risky (difficulty 4) row-2 expressway, Safety only one, and Safety's lap has the lower mean difficulty (1.46 against 1.50).

**A* lower bound.** k = min over edges of base_cost(e) / euclid(u, v), computed once per circuit and preset. Race effects only raise a cost, so k stays a lower bound for the whole race (section 5.4).

### 4.3 Pickup items for the resource planner

The Track Explorer's resource panel treats each optional pickup near the planned race route as a 0/1 knapsack item (`engine/pickups.py`). The DP and the greedy pick then choose among them.

- **Cost** is the extra time to collect the pickup, in whole tenths of a second, rounded up. It is the cheapest out-and-back trip from any vertex on the route, plus the 3 s stop time at a fuel station. A pickup on the route itself costs only that stop time (nothing, for nitro).
- **Benefit** is in seconds. One nitro boost lasts 4 s at 1.5× speed, which covers 6 s of normal driving, so it saves 4 × (1 − 1/1.5) ≈ 1.33 s. Fuel does not make a car faster; it only lowers the risk of a forced stop. A fuel station is therefore valued as its purchase cap (40 units) times 0.05 s per unit, a 2 s safety margin.
- **Budget** is 8 s (80 tenths) of extra time per race.

Cost and benefit are both in seconds, the unit a race is scored in, so the knapsack picks the pickups that are worth the most time within a fixed time allowance. The nitro value comes straight from the rules. The fuel value (`fuel_seconds_per_unit` in `config/ui.json`) is a judgement. It is set so that a full purchase (2 s) is worth less than the stop it costs (3 s), so fuel detours compete fairly with nitro instead of always winning. Two limitations: the out-and-back trip overestimates a detour when a car could rejoin the route further on, and each pickup is priced alone, even when two sit side by side.

### 4.4 Game rules

Every rule constant lives in `config/rules.json` and is loaded once into frozen dataclasses (`core/rules.py`). No number below is written in the code.

**Fuel.** The tank holds 100 units and every car starts full. Driving edge e costs

  fuel(e) = ⌈ fuelCost(e) × (1 + 0.1 × (difficulty(e) − 1)) × n ⌉, where n = 2 at the nitro rate and 1 otherwise.

Rounding up keeps every amount a whole unit, which is what the refuelling DP works in (section 5.10). The cost is fixed when the car enters the edge and taken when it reaches the end, and the car only sets off if it can pay for the whole edge.

**Nitro fuel.** The nitro rate is charged per road, not per second. A road entered with nitro on costs the full nitro rate, even if the 4 s boost ends halfway along it. When the player fires nitro in the middle of a road, the car pays the normal rate plus ⌈(nitro rate − normal rate) × the part of the road still ahead⌉ (`PitCrew.nitro_surcharge`). Nitro only starts if the tank can cover that. A car whose tank is short only for the nitro rate enters the road without nitro. A stop at an open station takes 3 s and buys at most 40 units, never past a full tank. Below 25% the HUD shows the fuel in the accent colour and the opponents look for a station.

**Speed.** A car drives an edge at distance / base time. A speed restriction caps that speed, oil multiplies it by 0.7, and nitro by 1.5 for 4 s. A car holds at most 3 nitro charges and starts with 1. Collecting a pickup adds one charge and switches the pickup off until a new booster event.

**Checkpoints and laps.** A checkpoint counts only when it is the next one in order. Reaching a later one first publishes `CHECKPOINT_MISSED` and counts nothing, so the car has to go back (spec rule 4.2.3). After the last checkpoint, the lap counts when the car reaches the lap line. Races are 2 or 3 laps (3 by default).

**Finish and time limit.** The race ends when every car has finished or retired, or at the time limit: twice the winner's time plus 30 s, or 600 s while nobody has finished. Results put finishers first by time, then the rest by laps done, checkpoints done, elapsed time and racer id. Championship points are 25, 18, 15, 12, 10, 8, 6, 4, 2, 1, plus 1 for the fastest lap.

**Points for cars that did not finish.** Every car gets the table points for its classified position, whether it finished, was still running at the time limit, or retired (DNF). In a four-car field a retired car therefore still scores at least 12 points. This keeps the rule simple and the same for every round: the classification decides the points, and finishers always rank above the rest. The fastest-lap bonus goes to the quickest completed lap of any car, ties to the lower racer id. A win counts for first place unless that car retired (`engine/championship.add_result`). Since finishers always rank first, the winner is a finisher whenever anyone finished.

**Race events.** The event scheduler (section 5.9) runs the circuit's event script:

| Event | Priority | Lasts | Effect |
| --- | --- | --- | --- |
| Road blockage | 1 | until a clear event | Road closed in both directions |
| Shortcut toggle | 2 | until toggled back | Opens or closes a shortcut for good |
| Oil spill | 3 | 20 s | Difficulty +2 (more fuel, more risk), speed × 0.7 |
| Speed restriction | 4 | 15 s | Speed capped at the event's value |
| Station availability | 5 | 30 s | Station switched on or off |
| Nitro booster | 6 | 25 s | Pickup switched on |

Events due at the same moment run in priority order, then in the order they were scheduled. A closure therefore takes effect before an oil spill on the same road in the same tick. When an event is scheduled, its expiry is scheduled with it, so an effect always ends exactly when it should, and cancelling the event also cancels its expiry.

**Overlapping effects.** Each road and vertex keeps a list of its active effects, and its state is always worked out again from that whole list (`core/effects.py`):

- any block closes the road;
- the largest oil penalty is added to the difficulty (two spills do not stack);
- the smallest speed cap wins;
- for a station or pickup, the newest on/off effect decides, and with none left it goes back to how the track was loaded.

So when one of two overlapping effects ends, the other stays in force. Shortcut toggles change the road's base state instead of adding an effect, so a toggle and a timed closure on the same shortcut never undo each other.

**Recovery policy.** It is the same for every racer, player or opponent:

1. **No open way on.** The car waits (`RACER_WAITING`). It tries again whenever an event fires and, for the player, whenever they give a new order. After 60 s of waiting it retires (DNF, "no route").
2. **Not enough fuel for the next edge.** A car short only for the nitro rate drops nitro and drives on. At an open station the car refuels. At a closed station it waits for the station to reopen, under the same 60 s limit. If another open station is in reach on the fuel left, the car waits, so a player can turn towards it; still short after 60 s, it runs out (`OUT_OF_FUEL`) and retires. Anywhere else it runs out at once.
3. **A road on the planned route changes.** The car re-plans once in that tick, after all of the tick's events (section 6). The two stored-route opponents instead take their stored detour, or wait.

**Elapsed time.** A car's elapsed time is the race clock. It keeps running while the car waits at a closed road or station and while it refuels (`RaceEngine.update_slot` sets it every tick), so waiting always costs time. When a car retires, its time is frozen at the moment it retired (`RaceEngine.retire`). That frozen time is the one used to rank it among the cars that did not finish.

**Opponent choices beyond the spec.** Two opponent rules go further than the spec's wording, on purpose:

- **Opponent 2 takes any open shortcut, not one fixed shortcut.** At each junction it looks at every open shortcut leaving it. It takes the one that rejoins its stored route furthest ahead, as long as it skips no checkpoint and does not cross the lap line; ties go to the lower edge id (`ShortcutAI.take_shortcut`). Our circuits have two or three shortcuts each, and a shortcut toggle event can open or close any of them. A single designated shortcut would need extra data in every track file and would leave the car on the long road whenever that one shortcut is closed. The rule stays deterministic and works unchanged on the generated circuit.
- **Opponents also top up above 25%.** Below 25% they fill up at the first open station, as the spec says. Above 25%, if the fuel left is less than the rest of the route needs, they buy what the refuelling DP plans for this stop (`threshold_refuel` in `engine/opponents.py`). The 25% rule alone can strand a car: at 30% it passes the last station before a long stretch, then drops below 25% where no station is left. The top-up buys that fuel while a station is still on the way. If the DP finds no feasible plan, the car fills up.

**Pickup planner.** The knapsack pickup plan (section 6) may spend at most 30 s on detours, counted in tenths of a second.

## 5. Algorithm design: graph, routing and generation

Each algorithm has one implementation in `src/srace/algorithms/`. The game, the Algorithm Lab, the tests and the experiments all call the same function. Each one takes optional `counters` and `tracer` arguments; when both are absent, they cost one check per step.

### 5.1 Breadth-first search (`traversal.bfs`)

```
BFS(G, s, t):
    dist[s] = 0; parent[s] = none; Q = [s]
    while Q not empty:
        v = Q.pop_front()
        if v == t: stop
        for each open edge (v, w):
            if w not in dist:
                dist[w] = dist[v] + 1; parent[w] = v; Q.push_back(w)
```

**Correctness.** The queue holds vertices in non-decreasing order of `dist`, and at most two distinct values at a time. So each vertex is first discovered along a path with the fewest edges. BFS ignores road length, which is why it is used for reachability, not for the best route. On S–T (one long road) versus S–A–B–T (three short roads), BFS picks S–T. Dijkstra picks whichever is cheaper.

**Complexity.** Each vertex is queued once and each edge examined at most twice: O(V + E) time, O(V) space.

**Gameplay use.** Track Explorer reachability, and the validator check that each checkpoint can reach the next.

### 5.2 Depth-first search (`traversal.dfs`, `components`, `find_cycle`, `dead_ends`, `bounded_simple_paths`, `bridges`)

DFS uses an explicit stack, so generated graphs never hit Python's recursion limit. Each stack frame holds a vertex, the road it arrived on and its next unexplored exit. DFS records discovery and finish times. An edge to a vertex that is still on the stack is a **back edge** and closes a cycle. Turning straight back along the road you arrived on is not counted as one.

```
DFS(G, s):
    discover(s); stack = [(s, no road, open exits of s)]
    while stack not empty:
        (v, in_road, exits) = top of stack
        if no exits left: pop; finish[v] = clock++; continue
        (e, w) = next exit of v
        if w not discovered:
            discover(w); parent[w] = v; push (w, e, open exits of w)
        else if w not finished and e != in_road:
            record back edge (e, v, w)          # w is on the stack: a cycle
discover(v): disc[v] = clock++
```

The other DFS functions reuse this loop:

- `find_cycle` runs DFS from each undiscovered vertex and stops at the first back edge.
- `components` runs the same stack search with one-way directions ignored, once from each vertex not yet seen. Each run collects one component.
- `dead_ends` runs two stack searches over moves (road, arrival vertex) instead of vertices, as described below.
- `bounded_simple_paths` keeps the stack but un-marks a vertex when it is popped, so a vertex can appear on many paths but only once on each.

- **Cycle.** `find_cycle` follows parent links from the back edge's tail up to its head. A back edge exists exactly when the drivable graph has a cycle.
- **Dead ends.** A car may not U-turn on a road. A *move* (edge, arrival vertex) is *good* if the car can still reach the finish from it. Good moves are found by an iterative DFS on the reversed move graph, starting from every arrival at the finish. A non-mandatory vertex is a dead end if a car can reach it but every way of arriving there is bad. This correctly flags both ends of a two-vertex spur, which a plain reachability test would miss. Time O(E · Δ), where Δ is the maximum degree.
- **Bounded paths.** `bounded_simple_paths(s, t, max_paths = 20, max_len = 40)` lists simple paths in DFS order. Listing all paths is exponential. The two caps limit the *output*, but not the work: before the DFS finds its few paths, it can explore exponentially many dead branches. On City Grid, finding 4 paths from vertex 5 to vertex 31 examined 34 million edges (about 25 s). An optional `max_steps` cap stops the search after that many edge checks, so the time is O(max_steps). The Track Explorer passes 10,000 (`config/ui.json`), about 10 ms. That covers the hardest pair on the other circuits (7,431 checks on Generated), and on City it returns the paths found so far. The validator runs without this cap, since it must not miss an alternative route.
- **Alternative route.** Start and finish are the same vertex (section 4.1), so a lap is not a simple path. We define the route over the legs: a route is start → checkpoint 1 → … → checkpoint n → finish, where each leg is a simple path of at most `max_len` = 40 edges. An *alternative route* is such a route that differs from the selected main route by at least one edge. The validator searches each leg with `bounded_simple_paths(here, target, max_paths = 2, max_len = 40)` and accepts the circuit if some leg has 2 paths (section 9). The Track Explorer lists up to 20 paths of at most 40 edges between two picked vertices and shows the first one that differs from every preset's optimum.
- **Bridges.** Iterative DFS low-link: tree edge (p, c) is a bridge if low[c] > disc[p]. The generator never places an obstacle on a bridge.

**Complexity.** dfs, components, find_cycle and bridges are O(V + E) time and O(V) space.

### 5.3 Dijkstra (`shortest_path.dijkstra`)

```
Dijkstra(G, s, t, cost):
    best[s] = 0; heap = {(0, s)}
    while heap not empty:
        (d, v) = heap.pop_min()
        if v closed: continue            # stale entry (lazy deletion)
        close v; if v == t: stop
        for each open edge e = (v, w), w not closed:
            if best[v] + cost(e) < best[w]:
                best[w] = best[v] + cost(e); parent[w] = e; heap.push((best[w], w))
```

**Correctness.** All costs are non-negative, and a property test checks this on random graphs. When v is popped, every other route to v must leave the closed set through a vertex whose cost is at least d, so best[v] is final. Heap keys are `(cost, vertex_id)`, so equal-cost routes come out the same every run. Stale entries are skipped rather than removed (lazy deletion). This is simple, but an outdated entry keeps using memory until it reaches the top. Zero-weight edges are allowed.

**Complexity.** Each relaxation pushes once, so there are O(E) pushes and pops on a binary heap: O((V + E) log V) time, O(V + E) space for the heap including stale entries. The heap is `algorithms/heap.MinHeap`, a data structure, not one of the graded algorithms.

### 5.4 A* (`shortest_path.astar`)

A* is Dijkstra with heap key `g(v) + h(v)`, where h(v) = k · euclid(v, target).

```
AStar(G, s, t, cost, h):
    g[s] = 0; heap = {(h(s), s)}
    while heap not empty:
        (f, v) = heap.pop_min()
        if v closed: continue            # stale entry
        close v; if v == t: stop
        for each open edge e = (v, w), w not closed:
            if g[v] + cost(e) < g[w]:
                g[w] = g[v] + cost(e); parent[w] = e; heap.push((g[w] + h(w), w))
```

**Admissible.** For every edge, cost(e) ≥ base_cost(e) ≥ k · euclid(u, v), by the definition of k (race effects only raise costs). Along any path, the straight-line distances add up to at least euclid(v, target), so h never overestimates.

**Consistent.** h(u) = k · euclid(u, t) ≤ k · euclid(u, v) + k · euclid(v, t) ≤ cost(u, v) + h(v), by the triangle inequality. So f never decreases along a path, and when a vertex is closed its g is already the cheapest. **A closed vertex is never reopened**: the implementation relies on this and skips closed vertices, both when popping and when relaxing. Consistency is the property that makes this safe. A heuristic that is admissible but not consistent can close a vertex too early, with a g that a later path beats. A* would then have to reopen that vertex, and our implementation does not support reopening. Every heuristic we pass is built by `make_heuristic` from the k above, so it is always consistent.

**Equal costs.** The unit tests check Dijkstra and A* against a Bellman-Ford oracle on 500 seeded random graphs. Experiment 2 found equal costs on all 320 queries.

**Complexity.** O((V + E) log V) worst case, the same as Dijkstra (h = 0 is Dijkstra). In practice it expands 10–63% fewer vertices (Experiment 2).

### 5.5 Checkpoint-aware routing (`routing.plan_route`)

```
plan_route(G, racer, preset):
    targets = checkpoints still due this lap + [lap line]
    repeat for every lap after this one: targets += all checkpoints + [lap line]
    here = racer's current vertex; cache = {}
    for target in targets:
        if (here, target) not in cache:
            cache[(here, target)] = AStar(G, here, target, preset cost, h for target)
        leg = cache[(here, target)]
        if leg not found: return infeasible, "no open route from here to target"
        append leg to plan; total += leg cost; here = target
    return plan
```

The route is a list of legs: current vertex → next checkpoint → … → lap boundary, then whole laps. Each leg is one A* search (or Dijkstra), and identical legs are reused across laps. Racers must pass checkpoints in order, so the best route is exactly the best leg routes joined together. A missed checkpoint can't be skipped, because every leg must end on it. If a leg is unreachable, the planner returns `is_feasible = False` with the reason; it never raises. `needs_replan` tells the engine to replan when a blocked or re-costed edge lies on the remaining route.

### 5.6 Prim's minimum spanning tree (`mst.prim`)

```
Prim(vertices, candidates):
    for each root not yet in the tree:
        add root; push its candidate edges as (length, id)
        while heap not empty:
            e = heap.pop_min()
            if both ends in tree: reject (would close a cycle)
            else accept e; add the outside end; push its edges
```

**Correctness.** By the cut property, the cheapest edge leaving the current tree is in some minimum spanning tree. A test checks Prim against a Kruskal oracle on random inputs. Restarting from unreached vertices turns a disconnected input into a forest.

**Complexity.** O(E log E) time, O(V + E) space.

**Why an MST alone isn't a playable track.** A tree has no cycles, so there are no alternative routes, no laps and no shortcuts. The generator therefore adds 20–30% extra roads and 2 shortcuts on top.

### 5.7 Backtracking placement (`backtracking.place`)

The generator places items in three searches. Each search tries a choice, checks the pruning rules, goes deeper, and undoes the choice if nothing below it fits.

1. **Checkpoints.** Choose the next checkpoint among vertices 2–3 edges from the previous one. *Prune:* the vertex is already used or reserved as a dead end. *Prune:* the last checkpoint has no way back to start.
2. **Fuel stations.** Find the first run of 3 consecutive legs with no station (counting the wrap into the next lap), and try only the route vertices in that run. *Prune:* the run has no free vertex. Any valid placement must cover that run, so restricting the choice there loses no solutions.
3. **Obstacles.** Choose a combination of edges, where each level only looks at edges after the previous pick. *Prune:* the edge is a bridge or a shortcut (an obstacle there could cut off part of the track). *Prune:* it shares a junction with another obstacle (they must be at least 2 edges apart).

Each rule only removes choices that would break a hard constraint, so pruning never loses a valid placement.

The checkpoint search shows the pattern; the station and obstacle searches follow it with their own candidates and rules.

```
place_checkpoints(chosen):
    if len(chosen) == checkpoint_count:
        if start reachable from last checkpoint (BFS): return chosen
        reject "no way back to start"; return fail
    here = last of chosen, or start
    for c in shuffled vertices 2–3 edges from here (BFS):
        if step budget spent: return fail
        if c is start, used or reserved: reject "vertex already used"; continue
        chosen.append(c)                          # try
        if place_checkpoints(chosen) succeeds: return chosen
        chosen.pop()                              # undo
    return fail
```

**Complexity.** Exponential in the worst case, about b^d for d placements with b candidates each. A step budget (`max_steps` in `config/generator.json`) caps the work. If the budget runs out, the generator records a rejection and tries a new layout. Every rejected choice is traced with the name of its rule, so the Lab can show it.

## 5. Algorithm design: priority queue, dynamic programming and greedy

### 5.8 Binary min-heap (`heap.MinHeap`): a supporting data structure

The heap is a **data structure**, not one of the algorithms the game is graded on. It is the priority queue that Dijkstra, A\*, Prim, Heap Sort, top-k, greedy and the event scheduler are built on. It is written by hand because the rules forbid `heapq` in `algorithms/`.

- **Array layout.** Entry i has children 2i + 1 and 2i + 2. `push` appends and sifts up; `pop` moves the last entry to the root and sifts down. Both are O(log n), since the tree has height ⌊log₂ n⌋.
- **Order.** Entries compare by `key(item)` (or a comparator), then by an insertion sequence number. Equal keys therefore leave in the order they arrived, which makes every run repeatable.
- **Heapify.** `heapify(items)` sifts down from the last parent to the root. It is O(n) rather than O(n log n), because most entries sit near the bottom and sift only a short way.
- **Lazy cancel.** `push` returns a handle; `cancel(handle)` only marks it, in O(1). A cancelled entry stays in the array until it reaches the root, where `pop` and `peek` throw it away. Pop is therefore O(log n) amortized: each cancelled entry is thrown away once.

**Lazy deletion trade-off.** It is simple and cancel is O(1), but cancelled entries keep their memory and are still sifted until they surface. Experiment 4 measures this: with half the events cancelled, comparisons per live pop double, from 21.7 to 44.1 at n = 10,000, while total pop time barely changes (section 8.4). The alternative, an index map with true removal, would make every sift update positions. Cancels are rare in a race (a cancelled event, or an effect ended early), so lazy deletion is the better fit.

### 5.9 Event scheduler (`engine/scheduler.EventScheduler`)

The scheduler is a MinHeap of race events keyed by (trigger time, priority, insertion sequence), with priorities from section 4.4.

```
schedule(event):
    if the target road or vertex is missing or the wrong type: reject with a reason
    push(event)
    if event has a duration: push(expiry at trigger_time + duration)
process_due(now):
    batch = {}
    while heap not empty and peek().trigger_time <= now:
        e = pop(); apply e through the effect resolver; publish its bus event
        add e's road or vertex to batch
    return batch
```

**Correctness.** The heap always returns the smallest (time, priority, sequence) key, and no two keys are equal because the sequence is unique. So events come out in exactly the order of a sort on that key; Experiment 4 checks this against a sort on 20 configurations. An expiry is pushed when its event is scheduled, so a 20 s spill ends 20 s after it starts even if many other events arrive in between.

**Complexity.** Schedule O(log n); `process_due` O(k log n) for k due events; cancel O(1) plus the effect removal. The batch lets the engine re-plan each car once per tick, not once per event.

### 5.10 Refuelling DP (`refuel.plan_refuel`)

**Problem.** A route visits stops 0 … m. Leg j, from stop j to j + 1, needs d[j] whole fuel units. Some stops sell fuel, at most P units per stop and never past the tank capacity C, and every stop that buys costs the same stop time. Find the purchases that reach the last stop with the least total stop time.

**State.** dp[j][f] = least stop time to arrive at stop j holding exactly f units (0 ≤ f ≤ C). Start: dp[0][start fuel] = 0, every other cell ∞.

```
for j in 0 … m−1:
    for every f with dp[j][f] < ∞:
        most = min(C − f, P) if stop j sells fuel else 0
        for a in max(0, d[j] − f) … most:
            time = dp[j][f] + (stop_time if a > 0 else 0)
            dp[j+1][f + a − d[j]] = min(dp[j+1][f + a − d[j]], time)
answer: least dp[m][f]; ties keep the most fuel left. Follow the stored choices back for the purchases.
```

**Correctness.** The only thing the future depends on is where the car is and how much fuel it holds, so (j, f) is a complete state and any optimal plan is an optimal plan to some (j, f) followed by an optimal plan from it (optimal substructure). The lower purchase bound d[j] − f makes every transition leave the car able to drive the leg, so the tank never goes below 0. If no cell in the last row is finite, the plan is reported infeasible with the first stop no plan reaches.

**Complexity.** There are (m + 1)(C + 1) states. In the straightforward version, a state can try up to C + 1 purchase amounts, which gives the spec's bound of O(m · C²) time. Our rules cap one purchase at P = 40 units (`max_purchase`), so a state tries at most P + 1 amounts, and the time is O(m · C · P). With C = 100 and P = 40 that is about 2.5 times less work than the C² bound. Space is O(m · C) for the table and the stored choices.

**Unreachable states.** Most cells are never reached. The car starts with one exact fuel level, and each leg only moves it down by d[j] or up by a purchase. A cell still at ∞ is unreachable, and the loop skips it without trying any purchase. So the real work is the number of reachable cells times the purchase choices, often well under the bound.

**The fuel unit.** Fuel is counted in whole units, rounded up per edge (section 4.4), so C = 100 gives 101 states per stop. Counting in tenths would make C = 1,000 and P = 400: ten times the states and ten times the purchase choices per state, about 100× the work. Experiment 3 measures 39× to 94× (some states are unreachable): a 40-stop plan takes 6 ms in whole units and 0.48 s in tenths. Whole units keep the planner fast enough to run mid-race. Rounding each edge up costs at most one unit per edge, and always in the safe direction.

### 5.11 0/1 knapsack DP (`knapsack.dp_knapsack`)

**Problem.** n items with whole-number cost cᵢ and benefit bᵢ, and a budget B. Choose a subset with total cost ≤ B and the largest total benefit.

**Recurrence.** T[i][w] = best benefit using the first i items with budget w:

  T[0][w] = 0; T[i][w] = max(T[i−1][w], T[i−1][w − cᵢ] + bᵢ if cᵢ ≤ w).

The rows are filled top to bottom. The trace-back walks up from T[n][B]: if T[i][w] ≠ T[i−1][w], item i was taken and w drops by cᵢ.

```
dp_knapsack(items, B):
    T[0][w] = 0 for every w in 0 … B
    for i in 1 … n:
        for w in 0 … B:
            T[i][w] = T[i−1][w]                                   # skip item i
            if cᵢ <= w and T[i−1][w − cᵢ] + bᵢ > T[i][w]:
                T[i][w] = T[i−1][w − cᵢ] + bᵢ                     # take item i
    chosen = []; w = B
    for i in n … 1:                                               # reconstruction
        if T[i][w] != T[i−1][w]: chosen.add(item i); w = w − cᵢ
    return T[n][B], chosen in input order
```

**Correctness.** By induction on i: an optimal subset of the first i items either leaves item i out, scoring T[i−1][w], or takes it and fills the rest of the budget optimally, scoring T[i−1][w − cᵢ] + bᵢ. The maximum of the two is therefore optimal. Tests check the DP against brute force over all 2ⁿ subsets for n ≤ 15, and Experiment 3 for n = 20.

**Complexity.** O(n · B) time and space. This is **pseudo-polynomial**: B is a number in the input, written in log B digits, so the running time is exponential in the input's length. Experiment 3 shows each 10× in B costing about 10× time at fixed n.

**The scalar cost and why it is defensible.** In the game, the items are optional pickups and the budget is detour time (section 6). Cost is the extra time of an out-and-back detour, in tenths of a second; benefit is also time: the seconds a nitro saves, or the fuel shortfall a stop covers, converted at the route's seconds per fuel unit. Cost and benefit share a unit, so "benefit greater than cost" means the detour wins time, and pickups that lose time are dropped before the DP. Out-and-back detours from different points on the route add up exactly, and the planner keeps at most one station (one stop covers the shortfall) and one nitro per free charge slot. So the items are independent and the benefits really add, which the 0/1 knapsack model assumes. Tenths of a second keep B at 300 for a 30 s budget, so the DP is instant.

### 5.12 Greedy pick (`knapsack.greedy_knapsack`)

Greedy pushes every item with positive benefit into a MinHeap ordered by benefit/cost, best first. Free items come first, and ties go to the lower id. It then takes each item that still fits. The ratios are compared as exact fractions, so float rounding never reorders them. Time O(n log n).

```
greedy_knapsack(items, B):
    heap = MinHeap ordered by key(item)
    for item in items:
        if item.benefit > 0: heap.push(item)          # zero-benefit items are dropped
    left = B; taken = {}
    while heap not empty:
        item = heap.pop()
        if item.cost <= left: taken.add(item); left = left − item.cost
    return total benefit of taken, taken in input order
key(item) = (0, 0, id) if cost = 0                    # free items first
            (1, −benefit/cost, id) otherwise          # best ratio, then lower id
```

**It is not optimal.** Two team counterexamples:

- Items (cost 6, benefit 7), (5, 5), (5, 5) with B = 10. Greedy takes the best ratio (7/6), after which nothing else fits: benefit 7. The DP takes the two 5s: benefit 10.
- Items (1, 2) and (50, 60) with B = 50. Greedy takes the tiny item (ratio 2) and blocks the large one: benefit 2. The DP takes the large one: benefit 60.

Greedy is optimal for the fractional knapsack, where an item can be cut, but not for 0/1. The pickup panel (G) shows the DP's and greedy's picks in two columns, so the player can see when they differ.

## 5. Algorithm design: sorting, top-k and the comparator

### 5.13 One total order (`core/comparator.py`)

Every sort and every top-k call uses one comparator, `ChampionshipComparator`. A record ranks above another if, in this order, it has:

1. more points,
2. more wins,
3. a smaller sum of finishing positions,
4. a faster fastest lap (a racer with no completed lap counts as infinitely slow),
5. a smaller racer id.

The racer id is unique, so two different records never compare equal. All three sorts must therefore return the same ranking, and a test checks this on random, sorted, reverse and duplicate-heavy inputs. The comparator counts its own calls, which the dashboard shows next to each sort.

### 5.14 Merge Sort (`sorting.merge_sort`)

```
MERGE-SORT(A, cmp):
    width = 1
    while width < n:
        for each pair of neighbouring runs of length width:
            merge them into the buffer, taking the left item on ties
        swap A and the buffer; width = 2 * width
```

**Correctness.** After the pass with width *w*, every block of length 2*w* is sorted, because merging two sorted runs gives a sorted run. After ⌈log₂ n⌉ passes the whole array is one run. Taking the left item on ties keeps equal items in their input order, so the sort is stable.

**Complexity.** Each pass reads and writes every item once: O(n) per pass, O(n log n) in total, in every case. The buffer takes O(n) extra space. The bottom-up form needs no recursion.

**Gameplay use.** The dashboard's default standings sort.

### 5.15 Quick Sort, 3-way (`sorting.quick_sort`)

```
QUICK-SORT(A, cmp, rng):
    stack = [(0, n - 1)]
    while stack not empty:
        (lo, hi) = stack.pop(); if lo >= hi: continue
        p = median of three positions sampled with rng
        swap A[lo] and A[p]; pivot = A[lo]
        partition A[lo..hi] into  < pivot | = pivot | > pivot
        push the larger side, then the smaller side
```

**Correctness.** After a partition, every item left of the equal block ranks above the pivot and every item right of it ranks below. The equal block is already in its final place. Each sub-range is sorted by the same argument, by induction on its length.

**Why 3-way and a sampled pivot.** Standings often contain many equal point totals. A two-way partition does quadratic work on many equal keys; the 3-way partition places the whole equal block in one pass. A fixed low/middle/high median can be forced into its worst case by sorted input. The three positions are sampled with a seeded `random.Random`, so the result stays deterministic while sorted and reverse inputs keep the expected O(n log n).

**Complexity.** O(n log n) expected, O(n²) worst case. Pushing the larger side first means the smaller side is handled next, so the stack never holds more than O(log n) ranges.

### 5.16 Heap Sort (`sorting.heap_sort`)

```
HEAP-SORT(A, cmp):
    heap = HEAPIFY(A)          # bottom-up, O(n)
    repeat n times: output heap.pop()
```

**Correctness.** The min-heap property puts the best remaining record at the root. Each pop removes it and restores the property, so the output is in rank order.

**Complexity.** Bottom-up heapify is O(n). Each of the n pops is O(log n). Total O(n log n) in every case. This version builds a new heap list, so it uses O(n) extra space.

### 5.17 Top-k (`topk.top_k_sized_heap`, `topk.top_k_heapify`)

```
TOP-K-SIZED-HEAP(A, k, cmp):          # heap top = worst of the k kept
    for each record x:
        if heap has fewer than k: push x
        else if x ranks above heap.top: pop; push x
    pop everything and reverse

TOP-K-HEAPIFY(A, k, cmp):
    heap = HEAPIFY(A); pop k times
```

**Correctness.** In the sized-heap version, after reading *i* records the heap holds the best min(*i*, *k*) of them: a new record enters only by replacing the worst kept one, and only if it ranks above it. In the heapify version, *k* pops return the *k* best records in order. Both results equal the first *k* items of a full sort, which a property test checks.

**Complexity.** Sized heap: O(n log k) time, O(k) space; it suits a stream of results. Heapify: O(n + k log n) time, O(n) space. Both beat a full O(n log n) sort when *k* is much smaller than *n*. The experiment in section 8 measures where that advantage disappears (Challenge 3).

**Gameplay use.** The projected championship top-k panel in the Racing screen and the top-k slider on the dashboard.

## 6. Integration: where each algorithm runs in the game

Every algorithm has one implementation in `src/srace/algorithms/`. The race, the generator, the Algorithm Lab, the tests and the experiments all import that same function.

### 6.1 Where each algorithm runs

| # | Algorithm | In the race and the screens | Offline and in the Lab |
| --- | --- | --- | --- |
| 1 | BFS | – | Validator: each checkpoint reaches the next; generator layout connectivity; Lab |
| 2 | DFS | – | Validator: cycles, dead ends, at least 2 routes, bridges (the generator keeps obstacles off bridges); Lab |
| 3 | Dijkstra | Opponent 3's route on every leg; the pickup planner's detour times; the validator's refuel route | Lab, Experiment 2 |
| 4 | A\* | Every `plan_route` call: the player's autopilot, re-plans after closures, the Tab route planner (all four presets) | Lab beside Dijkstra, Experiment 2 |
| 5 | Refuelling DP | The player's refuel prompt amount; every autopilot and opponent stop; the fuel-safe route fallback; checking a pickup plan | Validator (each circuit needs a feasible plan); Lab, Experiment 3 |
| 6 | Knapsack DP | The pickup plan (G in the Racing screen), which F follows | Lab, Experiment 3 |
| 7 | Greedy | The "quick pick" column beside the DP in the pickup plan | Lab, Experiment 3 |
| 8 | Backtracking | – | Generator: places checkpoints, stations, pickups and obstacles under pruning rules; Lab |
| 9 | Prim (MST) | – | Generator: the tree the circuit is grown from; Lab |
| 10 | Min-heap | The event scheduler; inside Dijkstra, A\*, greedy and top-k | Lab, Experiment 4 |
| 11 | Merge / Quick / Heap Sort | Championship standings after each race; the Dashboard's sort switch reports each one's comparisons and time | Lab, Experiment 5 |
| 12 | Top-k | The live projected standings during a race (K), and the Dashboard's top-k slider | Lab, Experiment 5 |

The generator and validator run when a circuit is made (`tools/gen_track.py`, `tools/author_tracks.py`); the circuit files they produce are what the race loads. The Generate Track screen, which would run them from the menu, is not part of this build.

### 6.2 One race tick

`RaceEngine.step(dt)` runs at a fixed 60 Hz in simulated time, whatever the frame rate, so a race gives the same log on every machine.

1. **Events.** `EventScheduler.process_due(now)` pops every due event in (time, priority, sequence) order and applies each through the effect resolver, which updates each road's state. Each applied event is published on the bus (`ROAD_BLOCKED`, `OIL_SPILL`, and so on), and the effects and sounds react to those messages only.
2. **One re-plan per car.** If any applied event touched a road on a car's remaining route (`needs_replan`), its driver plans again from the next point where it can turn. This happens once per tick, after all of the tick's events, and publishes `REROUTE` with the change in planned time.
3. **Movement.** Each car advances along its edge at its speed (section 4.4). Leftover time at the end of an edge carries over into the next one in the same tick, so a fast car never loses distance at a vertex.
4. **Arrival.** The car pays the edge's fuel, then the checkpoint or lap is counted, a nitro pickup is collected, and the driver may buy fuel at an open station.
5. **Checks.** Waiting, out of fuel, finishing and the time limit (section 4.4).
6. **Log and snapshot.** Notable events go into the race log, whose SHA-256 is the replay check: the same circuit always gives the same hash. A `TICK` message carries a read-only snapshot to the Racing screen. Rendering never changes the race.

### 6.3 Who drives each car

All four cars use one `Driver` interface: choose the next edge, react to changes, decide whether to refuel, decide whether to use nitro.

- **Player** (`PlayerDriver`): the autopilot on the chosen preset (A\* with the five-term cost), plus the player's orders. Keys 1–4 or a click pick the exit at the next junction; P changes the preset and re-plans; Space fires nitro at once; R accepts the refuel amount the refuelling DP suggests, adjustable with Left and Right; F follows the knapsack pickup plan.
- **Opponent 1, fixed route:** the circuit's stored main route each lap; the stored detour around a closed road, otherwise it waits.
- **Opponent 2, shortcut taker:** the same route, but it takes any open shortcut that skips no checkpoint and does not cross the lap line. With more than one, it takes the one that rejoins the route furthest ahead, ties to the lower edge id. This is a deliberate choice over one fixed shortcut, so the car still has a shortcut when one is closed (section 4.4).
- **Opponent 3, shortest distance:** Dijkstra with a distance-only cost on every leg, planned again after every event; when low on fuel with no station in reach on its route, it turns off to the nearest one.

All three opponents fill up below 25% fuel. Above that, they still buy what the refuelling DP says the rest of the route needs. This top-up goes beyond the spec's "first station below 25%" on purpose: without it, a car above 25% can pass the last station before a long stretch and run dry (section 4.4). If a preset's route cannot be refuelled at all, any route follower falls back to the shortest-distance route, which the validator guarantees can be.

### 6.4 Algorithm Lab on live data

From a race, L opens the Algorithm Lab on the race as it stands. Routes run from the player's position over the live graph, with its closures and effects. The refuel DP starts from the player's real fuel, and top-k runs on the projected standings. From the Dashboard, the Lab runs on the championship standings. These are the same function calls as the race makes, stepped one trace step at a time.

## 7. Testing

### 7.1 Approach

Correctness and timing are kept apart. `tests/` proves that each algorithm is right; `experiments/` measures speed, using inputs that the tests have already checked.

- **Tests first.** Each algorithm task started with its tests.
- **Oracles.** Property tests with `hypothesis` compare each algorithm with a simple, trusted oracle: `heapq` for the heap, `sorted()` for the sorts, brute force for the knapsack and refuelling DP, and Bellman-Ford for Dijkstra and A*. These library tools are allowed in `tests/` only.
- **Headless.** `tests/conftest.py` sets the SDL video and audio drivers to `dummy`, so screen and sound tests run without a window or a sound card, including in CI.
- **CI.** Every pull request runs `ruff check`, `ruff format --check` and `pytest -q`. A pull request merges only after CI passes and one teammate approves it.

### 7.2 Coverage by area

Test counts below are from `main` at the time of writing: 1,119 tests in total, all passing. Each `hypothesis` property test counts once, although it runs many generated cases; parametrized tests count once per case.

| Area | Files | Tests | Cases covered |
| --- | --- | --- | --- |
| Graph and track | `test_graph.py`, `test_track_io.py`, `test_models.py`, `test_circuits.py` | 42 | Directed and undirected roads, blocked edges, malformed track files, every circuit meets the spec minimums, every car finishes 3 laps inside the time cap |
| Traversal | `test_traversal.py` | 22 | Single vertex, disconnected, cyclic, dead ends, BFS minimum edge count (S–T vs S–A–B–T), unreachable target |
| Shortest paths and routing | `test_shortest_path.py`, `test_routing.py`, `test_cost.py` | 525 | Source = target, unreachable, blocked edge, equal-cost paths, zero weights, A* equals Dijkstra and Bellman-Ford, checkpoint order |
| Resources | `test_knapsack.py`, `test_refuel.py` | 27 | Zero-cost items, capacity limit, full tank, no station, infeasible plan; DP equals brute force |
| Generation | `test_mst.py`, `test_backtracking.py`, `test_track_generator.py`, `test_track_validator.py` | 28 | MST weight equals a brute-force check, pruning rules, valid seeds, rejected bad candidates |
| Heap and events | `test_heap.py`, `test_scheduler.py`, `test_bus.py`, `test_effects.py` | 52 | Ties by sequence number, lazy cancellation, heap order equals `heapq`, overlapping effects |
| Race engine | `test_rules.py` and the rest of `tests/engine/` (race, opponents, player, pickups, pickup planner, resources, championship, motion, progress, race log) | 77 | Checkpoint order, refuelling, waiting and DNF, opponent policies, deterministic race log, championship points |
| Sorting and ranking | `test_sorting.py`, `test_topk.py`, `test_comparator.py` | 23 | Empty, single, random, sorted, reverse, duplicate-heavy; all sorts agree; top-k equals a full-sort prefix; racer id breaks the last tie |
| Instrumentation and layers | `test_instrumentation.py`, `test_import_layers.py` | 11 | Counters and traces match; no-op hooks cost under 5%; layer and library rules |
| Experiments and tools | `tests/experiments/`, `test_make_zip.py`, `test_build_report.py`, `test_main.py` | 38 | Warm-up and run counts, CSV fields, seeded inputs repeat exactly, each experiment runs at small sizes, ZIP holds committed files only and leaves out team notes, report covers every section, headless result labels |
| Screens | `tests/ui/` (outside `lab/` and `explorer/`) | 65 | Scene stack, camera, themes, widgets, menus, settings saved and loaded, racing HUD, dashboard, sounds per action |
| Track Explorer | `tests/ui/explorer/` | 43 | Source and target picks, reachable set, route comparison, Custom preset, road closures |
| Algorithm Lab | `tests/ui/lab/` | 102 | Every algorithm steps forward and back on every circuit; each replay ends at the function's real result |
| Effects and sound | `tests/fx/`, `test_gen_sfx.py`, `test_vfx_debug.py` | 64 | Tweens, particle budget, event-to-effect mapping, reduced motion, cooldowns, ducking, generated files |

**Spec 9.1 minimum coverage.** Each case the spec lists, and the test that covers it. Paths are under `tests/`.

| Spec area | Case | Test |
| --- | --- | --- |
| Graph | Single vertex | `algorithms/test_traversal.py::test_single_vertex` |
| Graph | Disconnected | `algorithms/test_traversal.py::test_disconnected_components` |
| Graph | Cyclic | `algorithms/test_traversal.py::test_tree_has_no_cycle_but_triangle_does` |
| Graph | Branching | `algorithms/test_traversal.py::test_branching_dfs_times_nest` |
| Graph | Dead end | `algorithms/test_traversal.py::test_dead_end_spur_off_a_loop` |
| Graph | Directed | `algorithms/test_traversal.py::test_directed_edges_limit_reachability` |
| Graph | Undirected | `core/test_graph.py::test_undirected_edge_is_listed_at_both_ends` |
| Routing | Source = target | `algorithms/test_shortest_path.py::test_source_equals_target` |
| Routing | Unreachable target | `algorithms/test_shortest_path.py::test_unreachable_target` |
| Routing | Blocked edge | `algorithms/test_shortest_path.py::test_blocked_edge_forces_the_long_way_and_reopening_restores_it` |
| Routing | Equal-cost paths | `algorithms/test_shortest_path.py::test_equal_cost_paths_are_deterministic` |
| Routing | Zero-weight edges | `algorithms/test_shortest_path.py::test_zero_weight_edges_are_allowed` |
| Routing | Long route (3,000 vertices) | `algorithms/test_shortest_path.py::test_long_route` |
| Routing | Graph change during a race | `algorithms/test_routing.py::test_closing_a_road_mid_race_replans_around_it` |
| Resources | Insufficient fuel, infeasible plan | `algorithms/test_refuel.py::test_insufficient_fuel_without_station_is_infeasible` |
| Resources | Full tank | `algorithms/test_refuel.py::test_full_tank_needs_no_stop` |
| Resources | Unavailable station | `algorithms/test_refuel.py::test_unavailable_station_cannot_be_used` |
| Resources | Capacity limit | `algorithms/test_refuel.py::test_tank_capacity_limits_purchase` |
| Resources | Zero-cost pickup | `algorithms/test_knapsack.py::test_zero_budget_takes_only_free_items` |
| Resources | DP optimal | `algorithms/test_knapsack.py::test_dp_equals_brute_force` |
| Events | Simultaneous events | `engine/test_scheduler.py::test_simultaneous_events_apply_in_priority_order` |
| Events | Deterministic ties | `engine/test_scheduler.py::test_equal_time_and_priority_keep_insertion_order` |
| Events | Cancellation | `engine/test_scheduler.py::test_cancel_pending_event_and_its_expiry` |
| Events | Expiration | `engine/test_scheduler.py::test_temporary_event_expires_after_its_duration` |
| Events | Missing targets | `engine/test_scheduler.py::test_missing_or_wrong_target_is_rejected_without_crashing` |
| Events | Overlapping effects | `engine/test_scheduler.py::test_overlapping_oil_and_restriction_expire_separately` |
| Sorting | Empty, singleton, sorted, reverse-sorted | `algorithms/test_sorting.py::test_sorted_reverse_empty_and_singleton` |
| Sorting | Random records, same comparator | `algorithms/test_sorting.py::test_sorts_match_oracle_on_entries` |
| Sorting | Duplicate-heavy | `algorithms/test_sorting.py::test_duplicate_heavy_ints` |
| Sorting | Top-k equals full-sort prefix | `algorithms/test_topk.py::test_top_k_is_prefix_of_full_sort` |
| Sorting | Racer id breaks a full tie | `algorithms/test_sorting.py::test_racer_id_breaks_full_tie` |
| Integration | Complete race, multiple laps | `engine/test_race.py::test_full_field_finishes_every_lap_and_ranks_the_results` |
| Integration | Ordered checkpoints | `algorithms/test_routing.py::test_plan_visits_every_checkpoint_in_order_each_lap` |
| Integration | DNF | `engine/test_race.py::test_blocked_road_with_no_way_round_waits_then_retires` |
| Integration | Road closure | `algorithms/test_routing.py::test_closing_a_road_mid_race_replans_around_it` |
| Integration | Championship standings | `engine/test_championship.py::test_full_championship_runs_headless_and_every_sort_agrees` |

### 7.3 Notable checks

- **One implementation.** The Lab replay tests compare the replayed final state with the real return value: the sorted list, the heap pop order, the DP table and chosen items, the search path and the MST. A second copy of an algorithm for display would fail them.
- **All sorts agree.** Merge, Quick and Heap Sort return identical rankings on every input kind, because the comparator is a strict total order.
- **Tracing is cheap.** With no counters or tracer, each algorithm checks one boolean per step. A timing test keeps the overhead under 5%.
- **Determinism.** Inputs, quick sort pivots and generated tracks all take a seeded `random.Random`. The same seed gives the same result in every run.

### 7.4 Known gaps

- Two timing tests, for tracing overhead and for the particle budget per frame, can fail on a heavily loaded machine. Both pass when run alone and in CI.
- Screen tests check behaviour (keys, scene changes, sounds requested), not pixels. Visual checks were done by hand from screenshots.

## 8.1 Experiment 1: BFS and DFS

### Objective

Check that BFS and DFS take time linear in V + E, and that their results are correct (BFS gives the fewest edges; DFS finds the components and cycles).

### Environment

CPython 3.13.5 on x86_64 Linux (kernel 6.12). Every CSV row records the Python version, CPU and OS.

### Input generation

`gen_inputs.geometric_graph(n, degree, seed)` places n random points and joins them first with a random spanning tree, then with random extra roads, up to n × degree / 2 edges. Road length is never shorter than the straight line. The seed for size n and degree d is `1000 + 10n + d`, so every input can be rebuilt from its CSV row.

### Sizes

V = 100, 300, 1,000, 3,000, 10,000 and 20,000, at average degree 2, 4 and 8. The largest input has V + E = 100,000.

### Procedure

`experiments/harness.py`: 1 warm-up run, then 7 timed runs using `perf_counter_ns`, with the garbage collector off. Counters come from a separate run that isn't timed. Both searches start at vertex 0. Timing does not include data-structure initialisation: the graph is built once, before the timer starts, and each timed run covers only the search, including the visited map, queue or stack that the search itself allocates.

### Metrics

Time in ns (median and mean of the 7 runs, with the standard deviation in `exp1_summary.csv`), vertices visited and edges examined.

### Results

Raw data: `experiments/results/raw/exp1_traversal.csv`. Medians, means and standard deviations: `experiments/results/raw/exp1_summary.csv`. Correctness checks: `experiments/results/raw/exp1_checks.csv`. Chart: `experiments/results/charts/exp1_traversal.png`.

| V + E (degree 8) | BFS median | BFS mean | DFS median | DFS mean | Visited | Edges examined |
| --- | --- | --- | --- | --- | --- | --- |
| 500 | 0.13 ms | 0.13 ms | 0.24 ms | 0.25 ms | 100 | 800 |
| 100,000 | 97.7 ms | 99.5 ms | 139.2 ms | 141.7 ms | 20,000 | 160,000 |

![Experiment 1: BFS and DFS time and work against V + E](../experiments/results/charts/exp1_traversal.png)

### Interpretation

- The work counters are exactly linear on every input: both searches visit each reachable vertex once and examine each undirected edge twice (once from each end), so edges examined = 2E. That is the O(V + E) bound.
- On the log-log chart, the measured slope of time against V + E is 1.07–1.09 at degree 2 and 1.18–1.25 at degrees 4 and 8. A slope of 1 would be exactly linear; the excess comes from the cost per step rising, not the step count (see Limitations).
- DFS costs about 1.5× BFS per element. Each DFS step builds a list of exits and a stack frame, while BFS only appends to a queue.
- On every input up to V = 1,000, BFS matched a unit-weight Bellman-Ford oracle, DFS reached all V vertices, the component count was 1 (the generator joins everything), and `find_cycle` agreed with the test E > V − C.
- The fewest-edges property (BFS takes S–T over the shorter-distance S–A–B–T) is covered by `tests/algorithms/test_traversal.py`.

### Limitations

- Time per element rises from about 250–500 ns at the small sizes to about 1,000–1,400 ns at V + E = 100,000. The counters stay exactly linear, so the extra cost per step is not extra work. The likely cause is memory: Python's dicts and objects outgrow the CPU caches, so each step waits longer for memory.
- Timings come from one machine and a single run of the script.
- Inputs are connected and undirected. The directed and one-way cases are covered by the unit tests, not timed here.

### Conclusion

BFS and DFS do work exactly linear in V + E, and their running time grows linearly apart from cache effects at the largest sizes. Both give correct results on every checked input.

## 8.2 Experiment 2: Dijkstra and A*

### Objective

Show that Dijkstra and A* return equal route costs, measure how many vertices each one expands, and find where A* expands fewer, the same or more vertices than Dijkstra.

### Environment

CPython 3.13.5 on x86_64 Linux (kernel 6.12), as in Experiment 1.

### Input generation

- Square grids with side 10, 20, 32, 50, 71 and 100 (`gen_inputs.grid_graph`).
- Geometric graphs with V = 100, 400, 1,000, 2,500, 5,000 and 10,000 at degree 4.
- The four circuits in `data/tracks/`.

The edge cost is the game's `cost(e)` under the Balanced preset, using each graph's reference values. A* uses h(v) = k · euclid(v, target), with k from `astar_ratio`. Each graph gets 20 seeded (source, target) queries; the seed is `2000 + size`, and 2000 for the circuits.

### Procedure

Same harness as Experiment 1. One timed run solves all 20 queries, and the table below divides by 20. Timing does not include data-structure initialisation: the graph, the cost function, the A* ratio k and the query list are built before the timer starts. Each timed run does include what every search sets up for itself per query: its distance map and heap, and for A* the heuristic for that target. A separate untimed pass records each query's cost and counters in `experiments/results/raw/exp2_queries.csv`.

### Metrics

Time in ns (median and mean of the 7 runs, with the standard deviation in `exp2_summary.csv`), vertices expanded, edges relaxed, heap pushes and pops, route cost.

### Results

`experiments/results/raw/exp2_shortest_path.csv`, `experiments/results/raw/exp2_summary.csv`, `experiments/results/raw/exp2_queries.csv`, `experiments/results/charts/exp2_shortest_path.png`.

| Input | V | Dijkstra expanded | A* expanded | A* / Dijkstra | Median per query (Dijkstra → A*) | Mean per query (Dijkstra → A*) |
| --- | --- | --- | --- | --- | --- | --- |
| grid | 10,000 | 116,325 | 43,015 | 0.37 | 59.0 → 25.4 ms | 59.6 → 25.7 ms |
| geometric | 10,000 | 99,438 | 49,085 | 0.49 | 88.0 → 48.7 ms | 89.1 → 48.7 ms |
| City Grid | 32 | 335 | 155 | 0.46 | 118 → 68 µs | 118 → 68 µs |
| Generated | 34 | 370 | 220 | 0.59 | 186 → 250 µs* | 190 → 248 µs* |
| Harbor Loop | 21 | 239 | 161 | 0.67 | 61 → 43 µs | 64 → 45 µs |
| Mountain Pass | 20 | 196 | 176 | 0.90 | 41 → 39 µs | 42 → 40 µs |

Expanded counts are totals over the 20 queries.

![Experiment 2: Dijkstra and A* time per query and vertices expanded](../experiments/results/charts/exp2_shortest_path.png)

\* The Generated circuit was regenerated on 2026-12-04, when the validator began checking the estimated race time (section 9). Only its rows were re-measured, on a busier machine, so its times are not comparable with the other rows; A* being slower there is load noise. Expansion counts are deterministic and unaffected. Mountain Pass's road times were scaled by 1/1.2 the same day, so a race fits the time cap. Its layout is unchanged, and so are its expansion counts, so its timings stand.

### Interpretation

- **Equal costs.** All 320 queries return the same cost from both searches. The unit tests also check both against a Bellman-Ford oracle on 500 random graphs.
- **Fewer.** 307 of 320 queries. A* saves the most on grids (about 63% fewer expansions), where straight-line distance guides well. Geometric graphs save about half.
- **Equal.** 13 queries. One has source = target (1 expansion). Three have the target one road away (2 expansions), where there is nothing to prune. The other nine are Mountain Pass routes, where k is small (0.0014). On Mountain Pass the hairpins make roads much longer than the straight line between their ends, so k is small and h guides weakly. There, A* saves only 10% of expansions and only 1–2 µs per query, because computing h(v) eats most of the gain. In general, a weak heuristic can make A* slower in time even when it expands no more vertices.
- **More.** Never observed, and it cannot happen in this implementation. Because h is consistent, every vertex A* expands before the target has f = g + h ≤ C* (the optimal cost). Since h ≥ 0, that means g ≤ C*, so Dijkstra expands it too. The only possible difference is among vertices tied at exactly C*. Both searches break those ties the same way, by `(priority, vertex_id)`, so A* never expands a vertex that Dijkstra doesn't. A* could only expand more with an inconsistent heuristic or different tie-breaking, and the game uses neither.
- **Growth.** Time per query grows slightly faster than V, as O((V + E) log V) predicts. Heap operations, the log V part, are roughly 2.4× the number of expansions for Dijkstra on the largest grid.

### Limitations

- k is one global lower bound for each circuit and preset, so it is conservative. Effects only raise costs during a race, which makes the heuristic weaker but never wrong.
- The circuits are small (20–34 vertices), so their times are only a few microseconds and noisy.
- Results come from one machine.

### Conclusion

Dijkstra and A* always agree on cost. With the consistent heuristic, A* never expands more vertices than Dijkstra, and it expands 10–63% fewer depending on how closely road length tracks straight-line distance. Route planning stays well under a millisecond on every game circuit.

## 8.3 Experiment 3: Dynamic programming and greedy

### Objective

Show that the 0/1 knapsack DP is exact and pseudo-polynomial (its time grows with the budget B, not only with the item count n). Measure how far greedy by benefit per cost falls short. Show how the refuelling DP's state space grows when the fuel unit is finer.

### Environment

CPython 3.12.3 on x86_64 Linux (kernel 7.0). Every CSV row records the Python version, CPU and OS.

### Input generation

- **Knapsack.** `gen_inputs.knapsack_items(n, max_cost, 100, seed)` gives whole-number costs from 1 to max(10, B / 5) and benefits from 1 to 100, so about five to ten items fit whatever the budget. The seed for (n, B) is 3000 + 10n + B.
- **Refuelling.** A route of m legs, each needing 5 to 15 whole units (seed 3000 + m), with fuel sold at every third stop. "Whole" uses the game's tank C = 100 and purchase cap 40; "tenths" multiplies every amount, C and the cap by 10 (C = 1,000, cap 400).
- **Counterexamples.** The specification's example (items A, B and C, budget 10) and two hand-made item sets (below).

### Sizes

n = 5, 10, 20, 50, 100, 200 items at B = 50, 500, 5,000. Brute-force check at B = 50 for n = 5, 10, 15, 20. Refuelling with m = 5, 10, 20, 40 stops.

### Procedure

`experiments/harness.py`: 1 warm-up run, then 7 timed runs with `perf_counter_ns` and the garbage collector off. Counters come from a separate run that is not timed. Timing does not include data-structure initialisation of the inputs: the item lists and refuelling routes are built before the timer starts. Each timed run does include the DP table, or greedy's heap, that the algorithm allocates itself.

### Metrics

Time in ns (median and mean of the 7 runs, with the standard deviation in `exp3_summary.csv`), benefit, items chosen, DP cells filled and DP states.

### Results

| n = 200 | B = 50 | B = 500 | B = 5,000 |
| --- | --- | --- | --- |
| DP median | 0.97 ms | 11.5 ms | 126.1 ms |
| DP mean | 0.98 ms | 11.6 ms | 126.0 ms |
| DP cells filled | 10,200 | 100,200 | 1,000,200 |
| Greedy median | 4.7 ms | 4.1 ms | 4.9 ms |
| Greedy mean | 5.2 ms | 4.1 ms | 4.9 ms |
| Greedy / DP benefit | 1.000 | 0.993 | 0.993 |

| Counterexample | Items (cost, benefit) | B | Greedy | DP |
| --- | --- | --- | --- | --- |
| Specification example | A (6, 30), B (5, 24), C (5, 24) | 10 | 30 (A) | 48 (B + C) |
| Best ratio wastes budget | (6, 7), (5, 5), (5, 5) | 10 | 7 (item 0) | 10 (items 1, 2) |
| Small item blocks large | (1, 2), (50, 60) | 50 | 2 (item 0) | 60 (item 1) |

| Refuelling, m stops | 5 | 10 | 20 | 40 |
| --- | --- | --- | --- | --- |
| Whole units (C = 100), median | 0.09 ms | 0.60 ms | 2.5 ms | 6.1 ms |
| Whole units (C = 100), mean | 0.10 ms | 0.59 ms | 2.5 ms | 6.4 ms |
| Tenths (C = 1,000), median | 3.5 ms | 48.6 ms | 230 ms | 484 ms |
| Tenths (C = 1,000), mean | 3.6 ms | 47.5 ms | 231 ms | 489 ms |
| States, whole / tenths | 606 / 6,006 | 1,111 / 11,011 | 2,121 / 21,021 | 4,141 / 41,041 |

![Experiment 3: DP and greedy time, greedy quality, and the refuelling DP by fuel unit](../experiments/results/charts/exp3_dp_greedy.png)

Chart: `experiments/results/charts/exp3_dp_greedy.png`. Raw rows: `experiments/results/raw/exp3_dp_greedy.csv`, with medians, quality, brute-force and counterexample tables in the other `exp3_*.csv` files.

### Interpretation

- **Pseudo-polynomial.** The DP fills exactly n × (B + 1) cells on every input. At n = 200, each 10× step in B costs 11.9× and then 10.9× more time, and the chart's three DP lines sit about a factor of 10 apart. The input only grows with log B (its number of digits), so the time is exponential in the input length: pseudo-polynomial, not polynomial.
- **Greedy does not depend on B.** It is O(n log n) through `MinHeap`, so its three lines lie on top of each other. At B = 50 the DP is faster (0.97 ms against 4.7 ms at n = 200), because the table is small and greedy compares exact fractions. Greedy wins once B is large.
- **Exactness.** The DP matched the brute-force optimum for n = 5, 10, 15 and 20.
- **Greedy quality.** On random items, greedy was optimal on 12 of 18 inputs and never below 96.7% of the DP. The counterexamples show how badly it can fail. In the specification's example, A has the best ratio (5 per unit against 4.8), so greedy takes it and has 4 units left, too few for B or C: 30 against the DP's 48 (62.5%). The team's two cases give 70% and 3% of the optimum. Greedy is only safe when items can be taken in fractions.
- **Fuel unit.** Tenths multiply both the states and the purchase choices per state by 10, about 100× the work in theory. The measured slowdown is 39× to 94×, because unreachable states are skipped. Whole units keep a 40-stop plan at 6 ms, cheap enough to call during a race; 0.5 s in tenths is not (section 5.10).

### Limitations

- With B = 50 and n = 5 or 10 every item fits, so those brute-force and quality checks are trivial; n = 15 and 20 are the meaningful ones.
- Timings come from one machine and one run of the script.

### Conclusion

The knapsack DP is exact and its cost grows linearly in both n and B, which makes it pseudo-polynomial. Greedy is much cheaper for large budgets and usually close, but it can be arbitrarily bad, so the game's pickup panel shows it beside the DP's choice. For refuelling, whole fuel units keep the state space at m × 101 and the planner fast enough to run mid-race.

## 8.4 Experiment 4: Event priority queue

### Objective

Check that the race event queue always pops in (trigger time, priority, insertion sequence) order, including with cancellations and many ties. Measure insertion and extraction time separately, and check that the work per operation stays within the O(log n) bound.

### Environment

CPython 3.11.15 on Windows 11 (build 26300), Intel64 Family 6 Model 151, the same laptop as Experiment 5. Every CSV row records the Python version, CPU and OS.

### Input generation

`gen_inputs.race_events(n, cancel_fraction, tie_heavy, seed)` gives n events with a trigger time, a priority from 1 to 6 and a cancel flag. "Spread" inputs use up to 10n distinct times; "ties" inputs use only 5, so priority and insertion order decide most pops. Every CSV row records its seed.

### Sizes

n = 100, 1,000, 10,000 and 100,000 events, with 0%, 25% and 50% cancelled, each with spread and tie-heavy times. At n = 100,000 only the 0% and 50% spread cases run, and the scheduler stops at n = 10,000, to keep the run to a few minutes.

### Procedure

Three workloads, all timed by `experiments/harness.py` (1 warm-up run, 7 timed runs, `perf_counter_ns`, garbage collector off, counters from a separate untimed run):

- **`heap_push` (insertion):** push all n events into a fresh, empty `MinHeap` keyed by (time, priority, sequence).
- **`heap_pop` (extraction):** pop until the heap is empty. Cancelled entries are thrown away as they reach the top, and that work counts against the live pops.
- **`event_scheduler`:** the game's `EventScheduler` on a 50-road line graph. Every event is a 20 s oil spill, so each one also queues its expiry (2n heap entries). The flagged events are cancelled, then `process_due` applies everything, including the effect resolver.

Timing does not include data-structure initialisation. For `heap_push`, the event list is built before the timer starts; only creating the empty heap (O(1)) and the pushes are timed. For `heap_pop`, a new heap is filled and the flagged events are cancelled before the timer starts in every run, so only the pops are timed. For `event_scheduler`, the script, line graph and effect resolver are built outside; the scheduler's own setup, scheduling, cancelling and processing are timed. The order check pushes, cancels and pops in one untimed pass.

### Metrics

Time in ns (median and mean of the 7 runs, standard deviation in `exp4_summary.csv`), operations (pushes for `heap_push`, live pops for `heap_pop`, both for the scheduler), and comparisons and swaps per operation.

### Results

Work and time per operation, spread times, 0% cancelled (time per operation from the median run):

| n | Push compares per op | Push ns per op | Pop compares per op | 2 log₂ n | Pop ns per op | Scheduler ns per op |
| --- | --- | --- | --- | --- | --- | --- |
| 100 | 1.99 | 1,506 | 8.40 | 13.3 | 3,634 | 9,380 |
| 1,000 | 2.25 | 1,576 | 14.98 | 19.9 | 5,778 | 11,294 |
| 10,000 | 2.27 | 2,092 | 21.67 | 26.6 | 10,221 | 15,766 |
| 100,000 | 2.28 | 2,185 | 28.31 | 33.2 | 16,266 | – |

Total time for each phase, same inputs, median and mean of the 7 runs:

| n | Push all, median | Push all, mean | Pop all, median | Pop all, mean |
| --- | --- | --- | --- | --- |
| 100 | 0.15 ms | 0.16 ms | 0.36 ms | 0.37 ms |
| 1,000 | 1.58 ms | 1.59 ms | 5.78 ms | 5.81 ms |
| 10,000 | 20.9 ms | 19.8 ms | 102.2 ms | 102.5 ms |
| 100,000 | 218.4 ms | 214.3 ms | 1,626.6 ms | 1,630.4 ms |

![Experiment 4: comparisons and time per operation for push, pop and the scheduler](../experiments/results/charts/exp4_event_pq.png)

Chart: `experiments/results/charts/exp4_event_pq.png`. Raw rows: `experiments/results/raw/exp4_event_pq.csv`; medians, means and standard deviations in `exp4_summary.csv`, order checks in `exp4_order.csv`.

### Interpretation

- **Order.** In all 20 heap configurations, the popped sequence equalled the live events sorted by (time, priority, sequence). This includes the tie-heavy sets, where almost every pop is decided by priority or insertion order. Cancelled events never came out.
- **Extraction is log n.** Each 10× step in n adds 6.58, 6.69 and then 6.64 comparisons per pop, against 2 log₂ 10 = 6.64. Sift-down makes two comparisons per level (pick the smaller child, then compare it with the item) and the tree has log₂ n levels, so a pop costs about 2 log₂ n comparisons at most; the measured counts sit just under that line. Swaps are almost exactly half the comparisons, one per level.
- **Insertion is cheap on these inputs.** A push costs about 2.0 to 2.3 comparisons whatever n is. Sift-up is O(log n) in the worst case, but trigger times arrive in random order, so a new event usually stops one or two levels up; this is the known O(1) average for inserting random keys into a binary heap. Tie-heavy inputs behave the same (2.1 comparisons per push).
- **Cancellation cost.** Cancel itself is O(1). With 50% cancelled, comparisons per live pop double (21.7 to 44.1 at n = 10,000), because the cancelled entries still go through sift-down before they are thrown away. The total pop time barely changes (108.0 ms against 102.2 ms), since the same n entries leave the array either way. This is the lazy-deletion trade-off from section 5.8.
- **Time per operation.** Push time stays near 1.5 to 2.2 µs. Pop time grows from 3.6 µs to 16.3 µs, faster than its comparison count at n = 100,000, as the Python objects stop fitting in the CPU caches.
- **Scheduler overhead.** The full scheduler costs about 1.5 to 2.6× a bare pop per operation: it builds event records, schedules expiries and runs the effect resolver for every applied event. Its comparisons per operation follow the same log n trend.

### Limitations

- The scheduler's tie-heavy case at n = 10,000 is slower (24.5 µs per operation against 15.8 µs spread). With only 5 distinct times, about 200 oil spills overlap on each of the 50 roads, and the resolver re-scans a road's active effects on every add and remove. Real circuits have a handful of overlapping effects, so this does not affect play.
- Experiment 4 was re-run on a different machine from Experiment 3 when the two phases were split, so its times cannot be compared with the earlier Linux numbers. Comparison counts are deterministic and machine-independent.
- Timings come from one machine and one run of the script.

### Conclusion

The heap-based event queue keeps the required (time, priority, sequence) order under cancellation and heavy ties. Measured separately, extraction does about 2 log₂ n comparisons, the O(log n) bound, while insertion of randomly timed events costs a constant two or so. Lazy cancellation is O(1), but later pops do the sifting for the cancelled entries.

## 8.5 Experiment 5: Sorting and top-k

### Objective

Compare Merge Sort, 3-way Quick Sort and Heap Sort on championship standings, check that all
three produce the same ranking, and measure when a top-k selection beats a full sort (Challenge 3).

### Environment

Python 3.11.15, Intel64 Family 6 Model 151 (GenuineIntel), Windows 10.0.26300. Single process,
garbage collector disabled during timed runs. Each CSV row also records this environment.

### Input generation

`experiments/gen_inputs.standings(n, kind, seed=5)` builds `StandingRecord`s (points, wins,
position sum, fastest lap, racer id). Kinds:

- `random`: points and position sums from a wide range, random fastest laps.
- `sorted`: the random records already in championship order.
- `reverse`: the same records in reverse championship order.
- `duplicates`: points and position sums from only 3 values and 3 possible laps, so most
  records tie until the racer-id tie-breaker.

The seed, sizes and kinds are saved in `experiments/results/raw/exp5_inputs.json`, so any input can be rebuilt.

### Sizes

n = 10, 100, 1,000, 10,000 and 100,000. For top-k, k = 1, 10, n/2 and n-1.

### Procedure

For every (n, kind) the script first asserts that all three sorts return the same list and that
both top-k variants equal the first k records of that list. Then, through `experiments/harness.py`,
each algorithm gets 1 warm-up run and 7 timed runs with `time.perf_counter_ns`, a fresh copy of the
input per run, and one extra untimed run that collects counters. No tracer, file I/O or printing
happens inside the timed region. Timing does not include data-structure initialisation of the input:
the records and the fresh list copy for each run are made before the timer starts. Each timed run
includes the sort's own buffers, the top-k heap and a new comparator object.

### Metrics

Median and mean wall time in ms (with standard deviation over the 7 runs), comparator calls (`compare`) and
element moves (`swap`, plus `write` for merge sort).

### Results

Full sort, median ms (comparisons in brackets):

| n | input | Merge Sort | Quick Sort (3-way) | Heap Sort |
| --- | --- | --- | --- | --- |
| 1,000 | random | 4.16 (8,738) | 6.74 (11,501) | 9.64 (16,873) |
| 10,000 | random | 55.3 (123,731) | 81.8 (147,745) | 135.1 (235,550) |
| 100,000 | random | 815.6 (1,566,389) | 1,147.9 (1,919,529) | 1,912.1 (3,019,536) |
| 100,000 | sorted | 620.0 (877,968) | 1,187.4 (1,908,900) | 1,749.9 (2,926,640) |
| 100,000 | reverse | 614.8 (815,024) | 1,135.9 (1,902,839) | 1,797.2 (3,112,517) |
| 100,000 | duplicates | 1,081.1 (1,562,104) | 1,554.2 (1,938,079) | 2,245.8 (3,018,681) |

The same runs, mean ms ± standard deviation:

| n | input | Merge Sort | Quick Sort (3-way) | Heap Sort |
| --- | --- | --- | --- | --- |
| 1,000 | random | 4.14 ± 0.19 | 6.55 ± 0.28 | 9.84 ± 0.63 |
| 10,000 | random | 55.5 ± 0.7 | 82.7 ± 2.3 | 135.2 ± 1.7 |
| 100,000 | random | 814.2 ± 17.5 | 1,146.2 ± 25.6 | 1,916.3 ± 16.6 |
| 100,000 | sorted | 623.4 ± 11.5 | 1,189.0 ± 46.7 | 1,759.1 ± 38.9 |
| 100,000 | reverse | 614.1 ± 25.6 | 1,141.9 ± 32.4 | 1,797.6 ± 5.8 |
| 100,000 | duplicates | 1,080.2 ± 10.1 | 1,553.3 ± 6.9 | 2,263.1 ± 32.2 |

Top-k against a full Merge Sort, n = 100,000, random input, median ms (mean in brackets):

| k | size-k heap | heapify + extract | full Merge Sort |
| --- | --- | --- | --- |
| 1 | 46.2 (46.5) | 151.2 (152.4) | 815.6 (814.2) |
| 10 | 46.6 (47.1) | 145.3 (147.9) | 815.6 (814.2) |
| 50,000 | 1,685.2 (1,720.8) | 1,067.6 (1,073.0) | 815.6 (814.2) |
| 99,999 | 2,075.9 (2,086.3) | 1,953.9 (1,945.1) | 815.6 (814.2) |

All medians and means, with standard deviations: `experiments/results/raw/exp5_summary.md`.

![Experiment 5: sort time against n](../experiments/results/charts/exp5_sort_time.png)

![Experiment 5: comparisons against n, with an n log2 n overlay](../experiments/results/charts/exp5_sort_compares.png)

![Experiment 5: Quick Sort time by input kind](../experiments/results/charts/exp5_quick_kinds.png)

![Experiment 5: top-10 selection against a full sort](../experiments/results/charts/exp5_topk_k10.png)

Charts: `experiments/results/charts/exp5_sort_time.png` (time against n), `experiments/results/charts/exp5_sort_compares.png`
(comparisons with an n log2 n overlay), `experiments/results/charts/exp5_quick_kinds.png` (Quick Sort by input kind),
`experiments/results/charts/exp5_topk_k10.png` (top-10 against a full sort). Raw rows: `experiments/results/raw/exp5_sorting.csv`.

### Interpretation

- **All rankings agree.** The agreement assert passed for every n and kind, including the
  duplicate-heavy inputs, because the comparator is a total order (racer id breaks every tie).
  That is also why Heap Sort being unstable does not matter here.
- **Growth is n log n.** From 10,000 to 100,000 records the time grows by about 14.7× (Merge),
  14.0× (Quick) and 14.2× (Heap), close to the 12.5× that n log n predicts. Comparison counts sit
  under the n log2 n overlay for all three.
- **Merge Sort is fastest here** because every comparison is a Python call into the comparator, and
  Merge Sort makes the fewest of them (about 0.94 n log2 n on random input). Heap Sort makes about
  twice as many (sift-down compares both children), which matches its 2.3× higher time.
- **Merge Sort benefits from ordered input** (about 878k comparisons on sorted input against 1.57M on
  random), because a run is copied without comparisons once the other run is used up.
- **3-way Quick Sort is stable across input orders**: about 1.9M comparisons on random, sorted,
  reverse and duplicate-heavy input. An early version used the fixed low/middle/high positions for
  median-of-three and needed 22.3M comparisons on sorted input (10.8 s instead of 1.2 s): the
  3-way swaps reverse the upper part of each range, which defeats a fixed sample. Sampling the three
  positions with a seeded `random.Random` fixed it and keeps runs repeatable.
- **Duplicates.** Most duplicate-heavy records tie on points until the later keys, so each comparator
  call walks more fields and every sort is about 1.2–1.4× slower per comparison. The comparison
  counts stay the same because racer ids are unique.

### Limitations

- Times are Python wall-clock times on one laptop; absolute values will differ on other machines.
  Comparisons and swaps are the machine-independent measure.
- Every comparison goes through the comparator object, so the measured time is dominated by Python
  call overhead rather than by memory movement.
- Small sizes (n ≤ 100) take under 1 ms and are sensitive to timer resolution and noise.
- Only one seed per (n, kind) was measured.

### Conclusion

All three sorts produce identical rankings under the championship comparator and grow as n log n.
Merge Sort is the fastest and is used for the standings; Quick Sort and Heap Sort serve as
independent checks. For live top-k views with k much smaller than n, the size-k heap is an order of
magnitude faster than sorting everything, except on best-last input, where heapify + extract is
the better choice.

The Challenge 3 analysis (top-k against a full sort) is in section 9.3.

## 9. Advanced challenges 1 and 2, limitations

### Challenge 1: procedural track generation

`tools/gen_track.py --seed N` runs this pipeline (`algorithms/track_generator.py`), using one seeded `random.Random`:

1. **Points.** Dart-throwing Poisson-disc sampling: a random point is kept only if no kept point is closer than `min_distance`.
2. **Candidate roads.** Each point is joined to its 4 nearest neighbours, found with the shared MinHeap. Any separate components are then joined by their shortest possible road.
3. **Backbone.** Prim's MST over the candidates (section 5.6). A few tree leaves are reserved, so the circuit is guaranteed to have dead ends.
4. **Cycles and shortcuts.** 20–30% extra roads from the unused candidates (max degree 4). Then 2 shortcuts: short roads between vertices at least 3 roads apart, with difficulty at least 4.

   *Max-degree rule.* `can_join` in `algorithms/track_layout.py` refuses an extra road or a shortcut if either end already has 4 roads. It is a layout rule: with points only 91 apart, a fifth or sixth road at one junction would leave roads at angles too close to tell apart, and the junction hard to read. It is safe because it only prunes optional roads. The MST backbone already connects every vertex and is not capped, so the rule never disconnects the circuit. Cycles, alternative routes and shortcuts are still checked by the validator afterwards. If the rule leaves too few, the candidate is rejected and a new one is drawn, so the rule can cost a retry but never lets an unplayable circuit through. The hand-made City Grid is not generated, and has junctions with up to 6 roads.
5. **One-way roads.** About 10% of roads become one-way, never on a bridge or a shortcut. The validator rechecks reachability with directions.
6. **Placement.** Backtracking places checkpoints, fuel stations, nitro and obstacles (section 5.7).
7. **Validation.** `track_validator.validate_track` checks:
   - checkpoints reachable in order, and the lap return
   - a leg with at least 2 alternative routes. This is checked per leg, not on the whole start-finish route: the circuit passes if at least one leg (from one checkpoint to the next, or to or from the lap line) has 2 simple paths of at most 40 edges (`check_alternatives`). It still implies at least two distinct start-finish routes. Take the main route and swap that leg for whichever of its 2 paths the main route does not use. The two routes share every other leg, so they differ exactly where the leg paths differ. Two different simple paths between the same ends never have the same set of edges, so the new route differs from the main route by at least one edge, which is the definition in section 5.2.
   - at least one cycle and one dead end
   - minimum counts (10 checkpoints, 2 shortcuts, 1 fuel station, 1 nitro pickup, 1 obstacle, 3 difficulty levels, 2 intersections)
   - a feasible refuel plan from the refuelling DP over all laps, on the shortest-distance route and on the race route of each of the four presets. Racers drive their preset's route, which can skip the stations the shortest route passes, so checking only the shortest route could ship a circuit nobody can finish on fuel.
   - an estimated race time of at most 560 s (`max_race_seconds`): the driving time on the quickest route over all laps, plus refuelling stops. A race nobody has finished ends at 600 s, so a longer circuit could end with no finisher. Road events are left out of the estimate, so the 40 s gap absorbs them.

   It runs every check and lists all the reasons.
8. **Retry.** A rejected candidate is logged, and a new one is drawn from the same rng, up to 25 times.

**Settings.** The map is 1120 × 700 with points at least 91 apart, and 10 checkpoints each 2–3 roads after the last. With the first settings (a 1600 × 1000 map and 12 checkpoints 2–4 roads apart), a 3-lap race took an estimated 890–1,350 s, so no car could finish inside the cap.

**Results.** All 50 test seeds produce a valid circuit, taking 231 attempts in total. The rejections were 105 placements that ran out of step budget, 69 candidates over the race-time limit, 10 with no nitro pickup, and 1 whose preset routes run dry. The same seed always gives the same circuit, byte for byte. The rejection demo is `data/tracks/rejected_candidate.json`, seed 4, attempt 1: *"estimated race time 609 s, over the 560 s limit"*. Attempt 2 is rejected the same way (633 s), and attempt 3 is the shipped `data/tracks/circuit_generated.json`. Its estimate is 548 s, and in a headless race the leader finishes in 547.6 s. Its 3-lap race needs about 400 fuel units and 8 refuel stops on every preset route.

### Challenge 2: multi-objective route cost

Each route is scored on distance, time, fuel, risk (difficulty) and obstacles, folded into one weighted sum (section 4.2). The Explorer compares the Dijkstra optimum under each of the four presets, plus one DFS alternative, using `routing.compare_routes`. For each route it shows raw distance, time, fuel, the hardest road and the five cost terms under every preset. The Custom preset (`PresetBook.custom`) takes weights from five sliders and replans live. On City Grid the four presets give four different laps. Speed uses two blocks of the risky expressway, Safety uses one, and Safety's lap has the lowest mean difficulty.

The presets do not always disagree. Over a full 3-lap race, City Grid gives 4 distinct routes and Harbor Loop 3, but Mountain Pass and the generated circuit give the same route under every preset. Mountain Pass has few real choices: 6 of its 22 roads are one-way, and only 2 of the 14 legs the validator checks have a second simple path at all. The generated circuit has a second path on 5 of its 12 legs. Where a choice exists on these two circuits, the same option wins the weighted sum under all four presets. City Grid, with its grid of two-way streets, is where the presets show their differences.

**Limitation of one weighted sum.** A weighted sum can only find routes on the convex part of the Pareto front. A balanced route that is slightly worse on every objective, but never terrible on any, may never be chosen under any weights. The weights also mix units through the reference values, so changing the reference percentile changes which route wins. A Pareto search (keeping every non-dominated label per vertex) would show all the trade-offs. It costs far more than O((V + E) log V), so we kept the scalar cost and show the per-term breakdown instead.

### Limitations (graph and routing)

- k for A* is a single global bound for each circuit and preset. It is safe, but weak on winding circuits like Mountain Pass (Experiment 2).
- Dead-end analysis assumes no U-turns on a road, which matches the game's movement rule.
- The generator's Poisson sampling is dart-throwing: O(n²) per circuit. That's fine for about 34 points, but not for very large maps.
- Backtracking is capped by a step budget. A capped search can reject a layout that has a valid placement, so the generator simply retries.

### 9.3 Challenge 3: top-k versus a full sort

Measured in Experiment 5 (section 8.5), n = 100,000 random standings records. Charts: `experiments/results/charts/exp5_topk_k10.png`.

| k | size-k heap | heapify + extract | full Merge Sort |
| --- | --- | --- | --- |
| 1 | 46.2 ms | 151.2 ms | 815.6 ms |
| 10 | 46.6 ms | 145.3 ms | 815.6 ms |
| 50,000 | 1,685.2 ms | 1,067.6 ms | 815.6 ms |
| 99,999 | 2,075.9 ms | 1,953.9 ms | 815.6 ms |

- For **small k** the size-k heap wins clearly: k = 10 of 100,000 takes 46.6 ms against 815.6 ms for
  a full Merge Sort (about 17× faster). It makes about n comparisons, since most records lose to the
  current worst of the k kept and are rejected with one comparison. That is O(n log k) in the worst
  case and close to O(n) on random input.
- **Heapify + extract** costs O(n + k log n). The linear build dominates for small k (about 1.9 n
  comparisons), so it is 3× slower than the size-k heap at k = 10 but still 5.6× faster than a sort.
- For **large k** neither variant helps. At k = n/2 both are slower than Merge Sort, and at k = n-1
  they turn into a Heap Sort. The crossover on this machine is somewhere between k = 10 and k = n/2,
  so the live standings panel (k = 3 or 4 of 4 to 10 racers) and the dashboard top-k slider use top-k,
  and full standings use Merge Sort.
- **Input order matters for the size-k heap.** On reverse input every new record beats the current
  worst, so every record is pushed: k = 10 of 100,000 takes 590 ms on reverse input against 46.6 ms on
  random input. Heapify + extract does not depend on order (185.5 ms), so it is the safer choice when
  records arrive best-last.

## 10. Conclusion

Smart Racing Championship uses each of the twelve algorithms for a real gameplay decision. Cars plan and replan routes with Dijkstra and A*, the track is checked with BFS and DFS, a generated circuit grows from Prim's MST with backtracking placement, refuelling and pickups come from dynamic programming beside a greedy baseline, race events run through a min-heap, and the championship is ranked by three sorts that must agree.

Three design rules held the project together:

1. **One implementation per algorithm.** The game, the Algorithm Lab, the tests and the experiments call the same function. The Lab replays the trace that function emits, so what a student sees is what the game ran.
2. **A headless core.** The graph, algorithms and engine never import pygame. Races can be tested, timed and replayed without a window.
3. **Determinism.** Every random choice goes through a seeded generator, and ties are broken by id, so a seed always reproduces the same race.

### References

1. T. H. Cormen, C. E. Leiserson, R. L. Rivest and C. Stein, *Introduction to Algorithms*, 4th ed., MIT Press, 2022.
2. P. E. Hart, N. J. Nilsson and B. Raphael, "A Formal Basis for the Heuristic Determination of Minimum Cost Paths", *IEEE Transactions on Systems Science and Cybernetics*, 4(2), 1968.
3. R. Sedgewick and J. Bentley, "Quicksort is Optimal", Knuthfest, Stanford University, 2002 (3-way partitioning).
4. pygame-ce documentation, https://pyga.me/docs/

### Acknowledgements

Third-party libraries: pygame-ce, numpy, matplotlib, pytest, hypothesis and ruff. Fonts: Barlow Condensed and Inter, under the SIL Open Font License. Sound effects are synthesised by `tools/gen_sfx.py`; any CC0 assets are listed in `assets/CREDITS.md`.
