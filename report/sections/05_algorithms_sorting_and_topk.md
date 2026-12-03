## 5. Algorithm design: sorting, top-k and the comparator

### 5.x.1 One total order (`core/comparator.py`)

Every sort and every top-k call uses one comparator, `ChampionshipComparator`. A record ranks above another if, in this order, it has:

1. more points,
2. more wins,
3. a smaller sum of finishing positions,
4. a faster fastest lap (a racer with no completed lap counts as infinitely slow),
5. a smaller racer id.

The racer id is unique, so two different records never compare equal. All three sorts must therefore return the same ranking, and a test checks this on random, sorted, reverse and duplicate-heavy inputs. The comparator counts its own calls, which the dashboard shows next to each sort.

### 5.x.2 Merge Sort (`sorting.merge_sort`)

```
MERGE-SORT(A, cmp):
    width = 1
    while width < n:
        for each pair of neighbouring runs of length width:
            merge them into the buffer, taking the left item on ties
        swap A and the buffer; width = 2 * width
```

**Correctness.** After the pass with width *w*, every block of length 2*w* is sorted, because merging two sorted runs gives a sorted run. After ⌈log₂ n⌉ passes the whole array is one run. Taking the left item on ties keeps equal items in their input order, so the sort is stable.

**Complexity.** Each pass reads and writes every item once: O(n) per pass, O(n log n) in total, in every case. The buffer takes O(n) extra space. The bottom-up form needs no recursion.

**Gameplay use.** The dashboard's default standings sort.

### 5.x.3 Quick Sort, 3-way (`sorting.quick_sort`)

```
QUICK-SORT(A, cmp, rng):
    stack = [(0, n - 1)]
    while stack not empty:
        (lo, hi) = stack.pop(); if lo >= hi: continue
        p = median of three positions sampled with rng
        swap A[lo] and A[p]; pivot = A[lo]
        partition A[lo..hi] into  < pivot | = pivot | > pivot
        push the larger side, then the smaller side
```

**Correctness.** After a partition, every item left of the equal block ranks above the pivot and every item right of it ranks below. The equal block is already in its final place. Each sub-range is sorted by the same argument, by induction on its length.

**Why 3-way and a sampled pivot.** Standings often contain many equal point totals. A two-way partition does quadratic work on many equal keys; the 3-way partition places the whole equal block in one pass. A fixed low/middle/high median can be forced into its worst case by sorted input. The three positions are sampled with a seeded `random.Random`, so the result stays deterministic while sorted and reverse inputs keep the expected O(n log n).

**Complexity.** O(n log n) expected, O(n²) worst case. Pushing the larger side first means the smaller side is handled next, so the stack never holds more than O(log n) ranges.

### 5.x.4 Heap Sort (`sorting.heap_sort`)

```
HEAP-SORT(A, cmp):
    heap = HEAPIFY(A)          # bottom-up, O(n)
    repeat n times: output heap.pop()
```

**Correctness.** The min-heap property puts the best remaining record at the root. Each pop removes it and restores the property, so the output is in rank order.

**Complexity.** Bottom-up heapify is O(n). Each of the n pops is O(log n). Total O(n log n) in every case. This version builds a new heap list, so it uses O(n) extra space.

### 5.x.5 Top-k (`topk.top_k_sized_heap`, `topk.top_k_heapify`)

```
TOP-K-SIZED-HEAP(A, k, cmp):          # heap top = worst of the k kept
    for each record x:
        if heap has fewer than k: push x
        else if x ranks above heap.top: pop; push x
    pop everything and reverse

TOP-K-HEAPIFY(A, k, cmp):
    heap = HEAPIFY(A); pop k times
```

**Correctness.** In the sized-heap version, after reading *i* records the heap holds the best min(*i*, *k*) of them: a new record enters only by replacing the worst kept one, and only if it ranks above it. In the heapify version, *k* pops return the *k* best records in order. Both results equal the first *k* items of a full sort, which a property test checks.

**Complexity.** Sized heap: O(n log k) time, O(k) space; it suits a stream of results. Heapify: O(n + k log n) time, O(n) space. Both beat a full O(n log n) sort when *k* is much smaller than *n*. The experiment in section 8 measures where that advantage disappears (Challenge 3).

**Gameplay use.** The projected championship top-k panel in the Racing screen and the top-k slider on the dashboard.
