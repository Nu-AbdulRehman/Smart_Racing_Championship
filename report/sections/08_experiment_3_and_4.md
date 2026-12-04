## 8.3 Experiment 3: Dynamic programming and greedy

### Objective

Show that the 0/1 knapsack DP is exact and pseudo-polynomial (its time grows with the budget B, not only with the item count n). Measure how far greedy by benefit per cost falls short. Show how the refuelling DP's state space grows when the fuel unit is finer.

### Environment

CPython 3.12.3 on x86_64 Linux (kernel 7.0). Every CSV row records the Python version, CPU and OS.

### Input generation

- **Knapsack.** `gen_inputs.knapsack_items(n, max_cost, 100, seed)` gives whole-number costs from 1 to max(10, B / 5) and benefits from 1 to 100, so about five to ten items fit whatever the budget. The seed for (n, B) is 3000 + 10n + B.
- **Refuelling.** A route of m legs, each needing 5 to 15 whole units (seed 3000 + m), with fuel sold at every third stop. "Whole" uses the game's tank C = 100 and purchase cap 40; "tenths" multiplies every amount, C and the cap by 10 (C = 1,000, cap 400).
- **Counterexamples.** Two hand-made item sets (below).

### Sizes

n = 5, 10, 20, 50, 100, 200 items at B = 50, 500, 5,000. Brute-force check at B = 50 for n = 5, 10, 15, 20. Refuelling with m = 5, 10, 20, 40 stops.

### Procedure

`experiments/harness.py`: 1 warm-up run, then 7 timed runs with `perf_counter_ns` and the garbage collector off. Counters come from a separate run that is not timed. Building inputs is never timed.

### Metrics

Time in ns, benefit, items chosen, DP cells filled and DP states.

### Results

| n = 200 | B = 50 | B = 500 | B = 5,000 |
| --- | --- | --- | --- |
| DP median | 0.97 ms | 11.5 ms | 126.1 ms |
| DP cells filled | 10,200 | 100,200 | 1,000,200 |
| Greedy median | 4.7 ms | 4.1 ms | 4.9 ms |
| Greedy / DP benefit | 1.000 | 0.993 | 0.993 |

| Counterexample | Items (cost, benefit) | B | Greedy | DP |
| --- | --- | --- | --- | --- |
| Best ratio wastes budget | (6, 7), (5, 5), (5, 5) | 10 | 7 (item 0) | 10 (items 1, 2) |
| Small item blocks large | (1, 2), (50, 60) | 50 | 2 (item 0) | 60 (item 1) |

| Refuelling, m stops | 5 | 10 | 20 | 40 |
| --- | --- | --- | --- | --- |
| Whole units (C = 100) | 0.09 ms | 0.60 ms | 2.5 ms | 6.1 ms |
| Tenths (C = 1,000) | 3.5 ms | 48.6 ms | 230 ms | 484 ms |
| States, whole / tenths | 606 / 6,006 | 1,111 / 11,011 | 2,121 / 21,021 | 4,141 / 41,041 |

Chart: `experiments/results/charts/exp3_dp_greedy.png`. Raw rows: `experiments/results/raw/exp3_dp_greedy.csv`, with medians, quality, brute-force and counterexample tables in the other `exp3_*.csv` files.

### Interpretation

- **Pseudo-polynomial.** The DP fills exactly n × (B + 1) cells on every input. At n = 200, each 10× step in B costs 11.9× and then 10.9× more time, and the chart's three DP lines sit about a factor of 10 apart. The input only grows with log B (its number of digits), so the time is exponential in the input length: pseudo-polynomial, not polynomial.
- **Greedy does not depend on B.** It is O(n log n) through `MinHeap`, so its three lines lie on top of each other. At B = 50 the DP is faster (0.97 ms against 4.7 ms at n = 200), because the table is small and greedy compares exact fractions. Greedy wins once B is large.
- **Exactness.** The DP matched the brute-force optimum for n = 5, 10, 15 and 20.
- **Greedy quality.** On random items, greedy was optimal on 12 of 18 inputs and never below 96.7% of the DP. The two counterexamples show how badly it can fail: 70% and 3% of the optimum. Greedy is only safe when items can be taken in fractions.
- **Fuel unit.** Tenths multiply both the states and the purchase choices per state by 10, about 100× the work in theory. The measured slowdown is 39× to 94×, because unreachable states are skipped. Whole units keep a 40-stop plan at 6 ms, cheap enough to call during a race; 0.5 s in tenths is not (section 5.10).

### Limitations

- The specification's example (greedy 30, DP 48) is not included, because its item list was not available; the two counterexamples make the same point.
- With B = 50 and n = 5 or 10 every item fits, so those brute-force and quality checks are trivial; n = 15 and 20 are the meaningful ones.
- Timings come from one machine and one run of the script.

### Conclusion

The knapsack DP is exact and its cost grows linearly in both n and B, which makes it pseudo-polynomial. Greedy is much cheaper for large budgets and usually close, but it can be arbitrarily bad, so the game's pickup panel shows it beside the DP's choice. For refuelling, whole fuel units keep the state space at m × 101 and the planner fast enough to run mid-race.

## 8.4 Experiment 4: Event priority queue

### Objective

Check that the race event queue always pops in (trigger time, priority, insertion sequence) order, including with cancellations and many ties, and that the work per heap operation grows as log n.

### Environment

CPython 3.12.3 on x86_64 Linux (kernel 7.0). Every CSV row records the Python version, CPU and OS.

### Input generation

`gen_inputs.race_events(n, cancel_fraction, tie_heavy, seed)` gives n events with a trigger time, a priority from 1 to 6 and a cancel flag. "Spread" inputs use up to 10n distinct times; "ties" inputs use only 5, so priority and insertion order decide most pops. Every CSV row records its seed.

### Sizes

n = 100, 1,000, 10,000 and 100,000 events, with 0%, 25% and 50% cancelled, each with spread and tie-heavy times. At n = 100,000 only the 0% and 50% spread cases run, to keep the run near a minute.

### Procedure

Two workloads, both timed by `experiments/harness.py` (1 warm-up run, 7 timed runs, `perf_counter_ns`, garbage collector off, counters from a separate untimed run):

- **`min_heap`:** push every event into `MinHeap` keyed by (time, priority, sequence), cancel the flagged ones, then pop until empty.
- **`event_scheduler`:** the game's `EventScheduler` on a 50-road line graph. Every event is a 20 s oil spill, so each one also queues its expiry (2n heap entries). The flagged events are cancelled, then `process_due` applies everything, including the effect resolver.

### Metrics

Time in ns, operations (pushes plus live pops), and comparisons and swaps per operation.

### Results

| n | Compares per op (heap, 0% cancelled) | log₂ n | Heap ns per op | Scheduler ns per op |
| --- | --- | --- | --- | --- |
| 100 | 5.20 | 6.64 | 2,306 | 9,543 |
| 1,000 | 8.62 | 9.97 | 2,815 | 10,891 |
| 10,000 | 11.97 | 13.29 | 4,769 | 12,675 |
| 100,000 | 15.29 | 16.61 | 7,290 | – |

Chart: `experiments/results/charts/exp4_event_pq.png`. Raw rows: `experiments/results/raw/exp4_event_pq.csv`; medians in `exp4_summary.csv`, order checks in `exp4_order.csv`.

### Interpretation

- **Order.** In all 20 heap configurations, the popped sequence equalled the live events sorted by (time, priority, sequence). This includes the tie-heavy sets, where almost every pop is decided by priority or insertion order. Cancelled events never came out.
- **log n growth.** Each 10× step in n adds 3.42, 3.35 and then 3.32 comparisons per operation, against log₂ 10 = 3.32. The compares-per-operation lines run parallel to log₂ n, the O(log n) bound for push and pop. Swaps are almost exactly half the comparisons, because each sift step makes up to two comparisons and at most one swap.
- **Cancellation cost.** With 50% cancelled, comparisons per live operation rise from 12.0 to 16.1 at n = 10,000. Lazy deletion leaves cancelled entries in the array until they reach the top, so they are still sifted before being thrown away, and that work is charged to the live pops. Cancel itself is O(1). This is the trade-off discussed in section 5.8.
- **Time per operation** grows more slowly than the comparison count at small n, and faster at n = 100,000 (7.3 µs), as the Python objects stop fitting in the CPU caches.
- **Scheduler overhead.** The full scheduler costs about 3–4× the bare heap per operation: it builds event records, schedules expiries and runs the effect resolver for every applied event. Its comparisons per operation follow the same log n line.

### Limitations

- The scheduler's tie-heavy case at n = 10,000 is slower (19.6 µs per operation against 12.7 µs spread). With only 5 distinct times, about 200 oil spills overlap on each of the 50 roads, and the resolver re-scans a road's active effects on every add and remove. Real circuits have a handful of overlapping effects, so this does not affect play.
- Timings come from one machine and one run of the script.

### Conclusion

The heap-based event queue keeps the required (time, priority, sequence) order under cancellation and heavy ties, and its work per operation grows as log n, matching O(log n) push and pop. Lazy cancellation is O(1), but later pops do the sifting for the cancelled entries.
