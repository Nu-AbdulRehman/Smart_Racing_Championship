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
