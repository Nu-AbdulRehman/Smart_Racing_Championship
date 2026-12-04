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
