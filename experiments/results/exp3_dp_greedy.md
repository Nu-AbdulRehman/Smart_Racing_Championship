# Experiment 3: Dynamic programming and greedy

**Objective.** Show that the 0/1 knapsack DP is exact and pseudo-polynomial (time grows with the budget B, not only with the item count n), measure how far greedy by benefit-per-cost falls short, and show how the refuelling DP's state space grows with a finer fuel unit.

**Environment.** CPython 3.12.3 on x86_64 Linux (kernel 7.0). Every CSV row records the Python version, CPU and OS.

**Input generation.**
- Knapsack: `gen_inputs.knapsack_items(n, max_cost, 100, seed)` gives whole-number costs from 1 to `max(10, B / 5)` and benefits from 1 to 100, so roughly five to ten items fit whatever the budget. The seed for (n, B) is `3000 + 10n + B`.
- Refuelling: a route of m legs, each needing 5 to 15 whole units (seed `3000 + m`). Every third stop sells fuel. "Whole" units use the game's tank C = 100 and purchase cap 40; "tenths" multiply every fuel amount, C and the cap by 10 (C = 1,000, cap 400).
- Counterexamples: the specification's example (items A, B and C, budget 10) and two hand-made item sets (below).

**Sizes.** n = 5, 10, 20, 50, 100, 200 items at B = 50, 500, 5,000. Brute-force check at B = 50 for n = 5, 10, 15, 20. Refuelling with m = 5, 10, 20, 40 stops.

**Procedure.** `experiments/harness.py`: 1 warm-up run, then 7 timed runs using `perf_counter_ns`, with the garbage collector off. Counters come from a separate run that isn't timed. Building inputs is never timed.

**Metrics.** Time in ns, benefit, items chosen, DP cells filled and DP states.

**Results.** Raw data: `raw/exp3_dp_greedy.csv`. Medians: `raw/exp3_summary.csv`. Benefit comparison: `raw/exp3_quality.csv`. Brute-force check: `raw/exp3_brute_force.csv`. Counterexamples: `raw/exp3_counterexamples.csv`. Chart: `charts/exp3_dp_greedy.png`.

| n = 200 | B = 50 | B = 500 | B = 5,000 |
| --- | --- | --- | --- |
| DP median | 0.97 ms | 11.5 ms | 126.1 ms |
| DP cells filled | 10,200 | 100,200 | 1,000,200 |
| Greedy median | 4.7 ms | 4.1 ms | 4.9 ms |
| Greedy / DP benefit | 1.000 | 0.993 | 0.993 |

| Counterexample | Items (cost, benefit) | B | Greedy | DP |
| --- | --- | --- | --- | --- |
| Specification example | A (6, 30), B (5, 24), C (5, 24) | 10 | 30 (A) | 48 (B + C) |
| Best ratio wastes budget | (6, 7), (5, 5), (5, 5) | 10 | 7 (item 0) | 10 (items 1, 2) |
| Small item blocks large | (1, 2), (50, 60) | 50 | 2 (item 0) | 60 (item 1) |

| Refuelling, m stops | 5 | 10 | 20 | 40 |
| --- | --- | --- | --- | --- |
| Whole units (C = 100) | 0.09 ms | 0.60 ms | 2.5 ms | 6.1 ms |
| Tenths (C = 1,000) | 3.5 ms | 48.6 ms | 230 ms | 484 ms |
| States, whole / tenths | 606 / 6,006 | 1,111 / 11,011 | 2,121 / 21,021 | 4,141 / 41,041 |

**Interpretation.**
- **Pseudo-polynomial.** The DP fills exactly n × (B + 1) cells on every input. At n = 200, each 10× step in B costs 11.9× and then 10.9× more time. In the chart the three DP lines sit a factor of about 10 apart, one per budget. The input size only grows with log B (the number of digits), so this is exponential in the input length: pseudo-polynomial, not polynomial.
- **Greedy does not depend on B.** Greedy runs in O(n log n) through `MinHeap`, so its three lines lie on top of each other. At B = 50 the DP is actually faster than greedy (0.97 ms vs 4.7 ms at n = 200), because greedy compares exact fractions, while the DP table is small. Greedy wins once B is large.
- **Exactness.** The DP matched the brute-force optimum for n = 5, 10, 15 and 20.
- **Greedy quality.** On random items, greedy was optimal on 12 of 18 inputs and never worse than 96.7% of the DP (n = 20, B = 50). The two team cases show how badly it can fail: 70% and 3% of the optimum. Greedy is only safe when items can be taken in fractions.
- **Fuel unit.** Tenths multiply the states by exactly 10, and the purchase choices per state by 10 as well, so the work is O(m · C · P) with both C and P ten times larger: about 100× in theory. The measured slowdown is 39× to 94×, because many states are unreachable and are skipped. Whole units keep a 40-stop plan at 6 ms, which is cheap enough to call during a race; tenths at 0.5 s are not.

**Limitations.**
- The spec's example (greedy 30, DP 48) is not included yet. Its item list still needs to be copied from the assignment; the two team counterexamples cover the same point.
- With B = 50 and n = 5 or 10, every item fits, so the brute-force and quality checks are trivial there. The checks at n = 15 and 20 are the meaningful ones.
- Timings come from one machine and a single run of the script.

**Conclusion.** The knapsack DP is exact and its cost grows linearly in both n and B, which makes it pseudo-polynomial. Greedy is much cheaper for large budgets and usually close, but it can be arbitrarily bad, so the game shows it as the "quick pick" next to the DP's optimal choice. For refuelling, whole fuel units keep the state space at m × 101 and the planner fast enough to run mid-race.
