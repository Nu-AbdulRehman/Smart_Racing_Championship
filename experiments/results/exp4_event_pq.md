# Experiment 4: Event priority queue

## Objective

Check that the race event queue always pops in (trigger time, priority, insertion sequence) order, including with cancellations and many ties. Measure insertion and extraction time separately, and check that the work per operation stays within the O(log n) bound.

## Environment

CPython 3.11.15 on Windows 11 (build 26300), Intel64 Family 6 Model 151, the same laptop as Experiment 5. Every CSV row records the Python version, CPU and OS.

## Input generation

`gen_inputs.race_events(n, cancel_fraction, tie_heavy, seed)` gives n events with a trigger time, a priority from 1 to 6 and a cancel flag. "Spread" inputs use up to 10n distinct times; "ties" inputs use only 5, so priority and insertion order decide most pops. Every CSV row records its seed.

## Sizes

n = 100, 1,000, 10,000 and 100,000 events, with 0%, 25% and 50% cancelled, each with spread and tie-heavy times. At n = 100,000 only the 0% and 50% spread cases run, and the scheduler stops at n = 10,000, to keep the run to a few minutes.

## Procedure

Three workloads, all timed by `experiments/harness.py` (1 warm-up run, 7 timed runs, `perf_counter_ns`, garbage collector off, counters from a separate untimed run):

- **`heap_push` (insertion):** push all n events into a fresh, empty `MinHeap` keyed by (time, priority, sequence).
- **`heap_pop` (extraction):** pop until the heap is empty. Cancelled entries are thrown away as they reach the top, and that work counts against the live pops.
- **`event_scheduler`:** the game's `EventScheduler` on a 50-road line graph. Every event is a 20 s oil spill, so each one also queues its expiry (2n heap entries). The flagged events are cancelled, then `process_due` applies everything, including the effect resolver.

Timing does not include data-structure initialisation. For `heap_push`, the event list is built before the timer starts; only creating the empty heap (O(1)) and the pushes are timed. For `heap_pop`, a new heap is filled and the flagged events are cancelled before the timer starts in every run, so only the pops are timed. For `event_scheduler`, the script, line graph and effect resolver are built outside; the scheduler's own setup, scheduling, cancelling and processing are timed. The order check pushes, cancels and pops in one untimed pass.

## Metrics

Time in ns (median and mean of the 7 runs, standard deviation in `exp4_summary.csv`), operations (pushes for `heap_push`, live pops for `heap_pop`, both for the scheduler), and comparisons and swaps per operation.

## Results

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

![Experiment 4: comparisons and time per operation for push, pop and the scheduler](charts/exp4_event_pq.png)

Chart: `experiments/results/charts/exp4_event_pq.png`. Raw rows: `experiments/results/raw/exp4_event_pq.csv`; medians, means and standard deviations in `exp4_summary.csv`, order checks in `exp4_order.csv`.

## Interpretation

- **Order.** In all 20 heap configurations, the popped sequence equalled the live events sorted by (time, priority, sequence). This includes the tie-heavy sets, where almost every pop is decided by priority or insertion order. Cancelled events never came out.
- **Extraction is log n.** Each 10× step in n adds 6.58, 6.69 and then 6.64 comparisons per pop, against 2 log₂ 10 = 6.64. Sift-down makes two comparisons per level (pick the smaller child, then compare it with the item) and the tree has log₂ n levels, so a pop costs about 2 log₂ n comparisons at most; the measured counts sit just under that line. Swaps are almost exactly half the comparisons, one per level.
- **Insertion is cheap on these inputs.** A push costs about 2.0 to 2.3 comparisons whatever n is. Sift-up is O(log n) in the worst case, but trigger times arrive in random order, so a new event usually stops one or two levels up; this is the known O(1) average for inserting random keys into a binary heap. Tie-heavy inputs behave the same (2.1 comparisons per push).
- **Cancellation cost.** Cancel itself is O(1). With 50% cancelled, comparisons per live pop double (21.7 to 44.1 at n = 10,000), because the cancelled entries still go through sift-down before they are thrown away. The total pop time barely changes (108.0 ms against 102.2 ms), since the same n entries leave the array either way. This is the lazy-deletion trade-off from report section 5.8.
- **Time per operation.** Push time stays near 1.5 to 2.2 µs. Pop time grows from 3.6 µs to 16.3 µs, faster than its comparison count at n = 100,000, as the Python objects stop fitting in the CPU caches.
- **Scheduler overhead.** The full scheduler costs about 1.5 to 2.6× a bare pop per operation: it builds event records, schedules expiries and runs the effect resolver for every applied event. Its comparisons per operation follow the same log n trend.

## Limitations

- The scheduler's tie-heavy case at n = 10,000 is slower (24.5 µs per operation against 15.8 µs spread). With only 5 distinct times, about 200 oil spills overlap on each of the 50 roads, and the resolver re-scans a road's active effects on every add and remove. Real circuits have a handful of overlapping effects, so this does not affect play.
- Experiment 4 was re-run on a different machine from Experiment 3 when the two phases were split, so its times cannot be compared with the earlier Linux numbers. Comparison counts are deterministic and machine-independent.
- Timings come from one machine and one run of the script.

## Conclusion

The heap-based event queue keeps the required (time, priority, sequence) order under cancellation and heavy ties. Measured separately, extraction does about 2 log₂ n comparisons, the O(log n) bound, while insertion of randomly timed events costs a constant two or so. Lazy cancellation is O(1), but later pops do the sifting for the cancelled entries.
