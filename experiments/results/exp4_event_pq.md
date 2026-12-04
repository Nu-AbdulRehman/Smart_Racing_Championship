# Experiment 4: Event priority queue

**Objective.** Check that the race event queue always pops in (trigger time, priority, insertion sequence) order, including with cancellations and many ties, and that the work per heap operation grows as log n.

**Environment.** CPython 3.12.3 on x86_64 Linux (kernel 7.0). Every CSV row records the Python version, CPU and OS.

**Input generation.** `gen_inputs.race_events(n, cancel_fraction, tie_heavy, seed)` gives n events with a trigger time, a priority from 1 to 6, and a cancel flag. "Spread" inputs use up to 10n distinct times; "ties" inputs use only 5, so priority and insertion order decide most pops. The seed for each case is in every CSV row.

**Sizes.** n = 100, 1,000, 10,000 and 100,000 events, with 0%, 25% and 50% cancelled, each with spread and tie-heavy times. At n = 100,000 only the 0% and 50% spread cases run, to keep the run near a minute.

**Procedure.** Two workloads, both timed by `experiments/harness.py` (1 warm-up run, 7 timed runs, `perf_counter_ns`, garbage collector off, counters from a separate untimed run):
- `min_heap`: push every event into `MinHeap` keyed by (time, priority, sequence), cancel the flagged ones, then pop until empty.
- `event_scheduler`: the game's `EventScheduler` on a 50-road line graph. Every event is a 20-second oil spill, so each one also queues its own expiry event (2n heap entries); flagged events are cancelled; then `process_due` applies everything, including the effect resolver.

**Metrics.** Time in ns, operations (pushes plus live pops), comparisons and swaps per operation.

**Results.** Raw data: `raw/exp4_event_pq.csv`. Medians: `raw/exp4_summary.csv`. Order check: `raw/exp4_order.csv`. Chart: `charts/exp4_event_pq.png`.

| n | Compares per op (heap, 0% cancelled) | log2 n | Heap ns per op | Scheduler ns per op |
| --- | --- | --- | --- | --- |
| 100 | 5.20 | 6.64 | 2,306 | 9,543 |
| 1,000 | 8.62 | 9.97 | 2,815 | 10,891 |
| 10,000 | 11.97 | 13.29 | 4,769 | 12,675 |
| 100,000 | 15.29 | 16.61 | 7,290 | — |

**Interpretation.**
- **Order.** In all 20 heap configurations the popped sequence equalled sorting the live events by (time, priority, sequence). That includes the tie-heavy sets, where almost every pop is decided by priority or insertion order. Cancelled events never came out.
- **log n growth.** Each 10× step in n adds 3.42, 3.35 and then 3.32 comparisons per operation; log2(10) = 3.32. The chart's compares-per-operation lines run parallel to log2 n, which is the O(log n) bound for push and pop. Swaps are almost exactly half the comparisons, because each sift step makes up to two comparisons and at most one swap.
- **Cancellation cost.** With 50% cancelled, comparisons per live operation rise (16.1 vs 12.0 at n = 10,000). Lazy deletion leaves cancelled entries in the array until they reach the top, so they are still sifted and then thrown away; that work is charged to the live pops. Cancel itself is O(1). The trade-off is memory: cancelled entries hold their slot until popped.
- **Time per operation** grows more slowly than the comparison count at small n and faster at n = 100,000 (7.3 µs), as Python objects stop fitting in the CPU caches.
- **Scheduler overhead.** The full scheduler costs about 3–4× the bare heap per operation: it builds `Event` records, schedules expiries and runs the effect resolver for every applied event. Its comparisons per operation follow the same log n line.

**Limitations.**
- The scheduler's tie-heavy case at n = 10,000 is slower (19.6 µs per op vs 12.7 µs spread). With only 5 distinct times, about 200 oil spills overlap on each of the 50 roads, and the resolver re-scans a road's active effects on every add and remove. Real circuits have a handful of overlapping effects, so this does not affect play.
- Timings come from one machine and a single run of the script.

**Conclusion.** The heap-based event queue keeps the required (time, priority, sequence) order under cancellation and heavy ties, and its work per operation grows as log n, matching O(log n) push and pop. Lazy cancellation is O(1) but makes later pops do the sifting for cancelled entries.
