### 9.3 Challenge 3: top-k versus a full sort

Measured in Experiment 5 (section 8.5), n = 100,000 random standings records. Charts: `experiments/results/charts/exp5_topk_k10.png`.

| k | size-k heap | heapify + extract | full Merge Sort |
| --- | --- | --- | --- |
| 1 | 46.2 ms | 151.2 ms | 815.6 ms |
| 10 | 46.6 ms | 145.3 ms | 815.6 ms |
| 50,000 | 1,685.2 ms | 1,067.6 ms | 815.6 ms |
| 99,999 | 2,075.9 ms | 1,953.9 ms | 815.6 ms |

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
