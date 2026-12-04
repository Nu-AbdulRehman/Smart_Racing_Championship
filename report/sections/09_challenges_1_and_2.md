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
