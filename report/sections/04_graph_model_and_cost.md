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
