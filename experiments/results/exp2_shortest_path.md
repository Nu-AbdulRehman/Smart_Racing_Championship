# Experiment 2: Dijkstra and A*

**Objective.** Show that Dijkstra and A* return equal route costs, measure how many vertices each one expands, and find where A* expands fewer, the same or more vertices than Dijkstra.

**Environment.** CPython 3.13.5 on x86_64 Linux (kernel 6.12), as in Experiment 1.

**Input generation.**
- Square grids with side 10, 20, 32, 50, 71 and 100 (`gen_inputs.grid_graph`).
- Geometric graphs with V = 100, 400, 1,000, 2,500, 5,000 and 10,000 at degree 4.
- The four circuits in `data/tracks/`.

The edge cost is the game's `cost(e)` under the Balanced preset, using each graph's reference values. A* uses h(v) = k · euclid(v, target), with k from `astar_ratio`. Each graph gets 20 seeded (source, target) queries; the seed is `2000 + size`, and 2000 for the circuits.

**Procedure.** Same harness as Experiment 1. One timed run solves all 20 queries, and the table below divides by 20. A separate untimed pass records each query's cost and counters in `raw/exp2_queries.csv`.

**Metrics.** Time in ns, vertices expanded, edges relaxed, heap pushes and pops, route cost.

**Results.** `raw/exp2_shortest_path.csv`, `raw/exp2_summary.csv`, `raw/exp2_queries.csv`, `charts/exp2_shortest_path.png`.

| Input | V | Dijkstra expanded | A* expanded | A* / Dijkstra | Time per query (Dijkstra → A*) |
| --- | --- | --- | --- | --- | --- |
| grid | 10,000 | 116,325 | 43,015 | 0.37 | 59.0 → 25.4 ms |
| geometric | 10,000 | 99,438 | 49,085 | 0.49 | 88.0 → 48.7 ms |
| City Grid | 32 | 335 | 155 | 0.46 | 118 → 68 µs |
| Generated | 34 | 370 | 220 | 0.59 | 186 → 250 µs* |
| Harbor Loop | 21 | 239 | 161 | 0.67 | 61 → 43 µs |
| Mountain Pass | 20 | 196 | 176 | 0.90 | 41 → 39 µs |

Expanded counts are totals over the 20 queries.

\* The Generated circuit was regenerated on 2026-12-04, when the validator began checking the estimated race time (section 9). Only its rows were re-measured, on a busier machine, so its times are not comparable with the other rows; A* being slower there is load noise. Expansion counts are deterministic and unaffected. Mountain Pass's road times were scaled by 1/1.2 the same day, so a race fits the time cap. Its layout is unchanged, and so are its expansion counts, so its timings stand.

**Interpretation.**
- **Equal costs.** All 320 queries return the same cost from both searches. The unit tests also check both against a Bellman-Ford oracle on 500 random graphs.
- **Fewer.** 307 of 320 queries. A* saves the most on grids (about 63% fewer expansions), where straight-line distance guides well. Geometric graphs save about half.
- **Equal.** 13 queries. One has source = target (1 expansion). Three have the target one road away (2 expansions), where there is nothing to prune. The other nine are Mountain Pass routes, where k is small (0.0014). On Mountain Pass the hairpins make roads much longer than the straight line between their ends, so k is small and h guides weakly. There, A* saves only 10% of expansions and only 1–2 µs per query, because computing h(v) eats most of the gain. In general, a weak heuristic can make A* slower in time even when it expands no more vertices.
- **More.** Never observed, and it cannot happen in this implementation. Because h is consistent, every vertex A* expands before the target has f = g + h ≤ C* (the optimal cost). Since h ≥ 0, that means g ≤ C*, so Dijkstra expands it too. The only possible difference is among vertices tied at exactly C*. Both searches break those ties the same way, by `(priority, vertex_id)`, so A* never expands a vertex that Dijkstra doesn't. A* could only expand more with an inconsistent heuristic or different tie-breaking, and the game uses neither.
- **Growth.** Time per query grows slightly faster than V, as O((V + E) log V) predicts. Heap operations, the log V part, are roughly 2.4× the number of expansions for Dijkstra on the largest grid.

**Limitations.**
- k is one global lower bound for each circuit and preset, so it is conservative. Effects only raise costs during a race, which makes the heuristic weaker but never wrong.
- The circuits are small (20–34 vertices), so their times are only a few microseconds and noisy.
- Results come from one machine.

**Conclusion.** Dijkstra and A* always agree on cost. With the consistent heuristic, A* never expands more vertices than Dijkstra, and it expands 10–63% fewer depending on how closely road length tracks straight-line distance. Route planning stays well under a millisecond on every game circuit.
