# Experiment 5: Sorting and top-k

## Objective

Compare Merge Sort, 3-way Quick Sort and Heap Sort on championship standings, check that all
three produce the same ranking, and measure when a top-k selection beats a full sort (Challenge 3).

## Environment

Python 3.11.15, Intel64 Family 6 Model 151 (GenuineIntel), Windows 10.0.26300. Single process,
garbage collector disabled during timed runs. Each CSV row also records this environment.

## Input generation

`experiments/gen_inputs.standings(n, kind, seed=5)` builds `StandingRecord`s (points, wins,
position sum, fastest lap, racer id). Kinds:

- `random`: points and position sums from a wide range, random fastest laps.
- `sorted`: the random records already in championship order.
- `reverse`: the same records in reverse championship order.
- `duplicates`: points and position sums from only 3 values and 3 possible laps, so most
  records tie until the racer-id tie-breaker.

The seed, sizes and kinds are saved in `raw/exp5_inputs.json`, so any input can be rebuilt.

## Sizes

n = 10, 100, 1,000, 10,000 and 100,000. For top-k, k = 1, 10, n/2 and n-1.

## Procedure

For every (n, kind) the script first asserts that all three sorts return the same list and that
both top-k variants equal the first k records of that list. Then, through `experiments/harness.py`,
each algorithm gets 1 warm-up run and 7 timed runs with `time.perf_counter_ns`, a fresh copy of the
input per run, and one extra untimed run that collects counters. No tracer, file I/O or printing
happens inside the timed region.

## Metrics

Median wall time in ms (with standard deviation over the 7 runs), comparator calls (`compare`) and
element moves (`swap`, plus `write` for merge sort).

## Results

Full sort, median ms (comparisons in brackets):

| n | input | Merge Sort | Quick Sort (3-way) | Heap Sort |
| --- | --- | --- | --- | --- |
| 1,000 | random | 4.16 (8,738) | 6.74 (11,501) | 9.64 (16,873) |
| 10,000 | random | 55.3 (123,731) | 81.8 (147,745) | 135.1 (235,550) |
| 100,000 | random | 815.6 (1,566,389) | 1,147.9 (1,919,529) | 1,912.1 (3,019,536) |
| 100,000 | sorted | 620.0 (877,968) | 1,187.4 (1,908,900) | 1,749.9 (2,926,640) |
| 100,000 | reverse | 614.8 (815,024) | 1,135.9 (1,902,839) | 1,797.2 (3,112,517) |
| 100,000 | duplicates | 1,081.1 (1,562,104) | 1,554.2 (1,938,079) | 2,245.8 (3,018,681) |

Top-k against a full Merge Sort, n = 100,000, random input, median ms:

| k | size-k heap | heapify + extract | full Merge Sort |
| --- | --- | --- | --- |
| 1 | 46.2 | 151.2 | 815.6 |
| 10 | 46.6 | 145.3 | 815.6 |
| 50,000 | 1,685.2 | 1,067.6 | 815.6 |
| 99,999 | 2,075.9 | 1,953.9 | 815.6 |

Charts: `charts/exp5_sort_time.png` (time against n), `charts/exp5_sort_compares.png`
(comparisons with an n log2 n overlay), `charts/exp5_quick_kinds.png` (Quick Sort by input kind),
`charts/exp5_topk_k10.png` (top-10 against a full sort). Raw rows: `raw/exp5_sorting.csv`.

## Interpretation

- **All rankings agree.** The agreement assert passed for every n and kind, including the
  duplicate-heavy inputs, because the comparator is a total order (racer id breaks every tie).
  That is also why Heap Sort being unstable does not matter here.
- **Growth is n log n.** From 10,000 to 100,000 records the time grows by about 14.7× (Merge),
  14.0× (Quick) and 14.2× (Heap), close to the 12.5× that n log n predicts. Comparison counts sit
  under the n log2 n overlay for all three.
- **Merge Sort is fastest here** because every comparison is a Python call into the comparator, and
  Merge Sort makes the fewest of them (about 0.94 n log2 n on random input). Heap Sort makes about
  twice as many (sift-down compares both children), which matches its 2.3× higher time.
- **Merge Sort benefits from ordered input** (about 878k comparisons on sorted input against 1.57M on
  random), because a run is copied without comparisons once the other run is used up.
- **3-way Quick Sort is stable across input orders**: about 1.9M comparisons on random, sorted,
  reverse and duplicate-heavy input. An early version used the fixed low/middle/high positions for
  median-of-three and needed 22.3M comparisons on sorted input (10.8 s instead of 1.2 s): the
  3-way swaps reverse the upper part of each range, which defeats a fixed sample. Sampling the three
  positions with a seeded `random.Random` fixed it and keeps runs repeatable.
- **Duplicates.** Most duplicate-heavy records tie on points until the later keys, so each comparator
  call walks more fields and every sort is about 1.2–1.4× slower per comparison. The comparison
  counts stay the same because racer ids are unique.

## Challenge 3: top-k versus a full sort

- For **small k** the size-k heap wins clearly: k = 10 of 100,000 takes 46.6 ms against 815.6 ms for
  a full Merge Sort (about 17× faster). It makes about n comparisons, since most records lose to the
  current worst of the k kept and are rejected with one comparison. That is O(n log k) in the worst
  case and close to O(n) on random input.
- **Heapify + extract** costs O(n + k log n). The linear build dominates for small k (about 1.9 n
  comparisons), so it is 3× slower than the size-k heap at k = 10 but still 5.6× faster than a sort.
- For **large k** neither variant helps. At k = n/2 both are slower than Merge Sort, and at k = n-1
  they turn into a Heap Sort. The crossover on this machine is somewhere between k = 10 and k = n/2,
  so the live standings panel (k = 3 or 4 of 4 to 10 racers) and the dashboard top-k slider use top-k,
  and full standings use Merge Sort.
- **Input order matters for the size-k heap.** On reverse input every new record beats the current
  worst, so every record is pushed: k = 10 of 100,000 takes 590 ms on reverse input against 46.6 ms on
  random input. Heapify + extract does not depend on order (185.5 ms), so it is the safer choice when
  records arrive best-last.

## Limitations

- Times are Python wall-clock times on one laptop; absolute values will differ on other machines.
  Comparisons and swaps are the machine-independent measure.
- Every comparison goes through the comparator object, so the measured time is dominated by Python
  call overhead rather than by memory movement.
- Small sizes (n ≤ 100) take under 1 ms and are sensitive to timer resolution and noise.
- Only one seed per (n, kind) was measured.

## Conclusion

All three sorts produce identical rankings under the championship comparator and grow as n log n.
Merge Sort is the fastest and is used for the standings; Quick Sort and Heap Sort serve as
independent checks. For live top-k views with k much smaller than n, the size-k heap is an order of
magnitude faster than sorting everything, except on best-last input, where heapify + extract is
the better choice.
