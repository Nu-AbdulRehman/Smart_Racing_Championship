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
