# Experiment 1: BFS and DFS

**Objective.** Check that BFS and DFS take time linear in V + E, and that their results are correct (BFS gives the fewest edges; DFS finds the components and cycles).

**Environment.** CPython 3.13.5 on x86_64 Linux (kernel 6.12). Every CSV row records the Python version, CPU and OS.

**Input generation.** `gen_inputs.geometric_graph(n, degree, seed)` places n random points and joins them first with a random spanning tree, then with random extra roads, up to n × degree / 2 edges. Road length is never shorter than the straight line. The seed for size n and degree d is `1000 + 10n + d`, so every input can be rebuilt from its CSV row.

**Sizes.** V = 100, 300, 1,000, 3,000, 10,000 and 20,000, at average degree 2, 4 and 8. The largest input has V + E = 100,000.

**Procedure.** `experiments/harness.py`: 1 warm-up run, then 7 timed runs using `perf_counter_ns`, with the garbage collector off. Counters come from a separate run that isn't timed. Both searches start at vertex 0. Building the graph is never timed.

**Metrics.** Time in ns, vertices visited and edges examined.

**Results.** Raw data: `raw/exp1_traversal.csv`. Medians: `raw/exp1_summary.csv`. Correctness checks: `raw/exp1_checks.csv`. Chart: `charts/exp1_traversal.png`.

| V + E (degree 8) | BFS median | DFS median | Visited | Edges examined |
| --- | --- | --- | --- | --- |
| 500 | 0.13 ms | 0.24 ms | 100 | 800 |
| 100,000 | 97.7 ms | 139.2 ms | 20,000 | 160,000 |

**Interpretation.**
- The work counters are exactly linear on every input: both searches visit each reachable vertex once and examine each undirected edge twice (once from each end), so edges examined = 2E. That is the O(V + E) bound.
- On the log-log chart, the measured slope of time against V + E is 1.07–1.09 at degree 2 and 1.18–1.25 at degrees 4 and 8. A slope of 1 would be exactly linear; the excess comes from the cost per step rising, not the step count (see Limitations).
- DFS costs about 1.5× BFS per element. Each DFS step builds a list of exits and a stack frame, while BFS only appends to a queue.
- On every input up to V = 1,000, BFS matched a unit-weight Bellman-Ford oracle, DFS reached all V vertices, the component count was 1 (the generator joins everything), and `find_cycle` agreed with the test E > V − C.
- The fewest-edges property (BFS takes S–T over the shorter-distance S–A–B–T) is covered by `tests/algorithms/test_traversal.py`.

**Limitations.**
- Time per element rises from about 250–500 ns at the small sizes to about 1,000–1,400 ns at V + E = 100,000. The counters stay exactly linear, so the extra cost per step is not extra work. The likely cause is memory: Python's dicts and objects outgrow the CPU caches, so each step waits longer for memory.
- Timings come from one machine and a single run of the script.
- Inputs are connected and undirected. The directed and one-way cases are covered by the unit tests, not timed here.

**Conclusion.** BFS and DFS do work exactly linear in V + E, and their running time grows linearly apart from cache effects at the largest sizes. Both give correct results on every checked input.
