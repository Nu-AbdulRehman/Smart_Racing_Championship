## 5. Algorithm design: priority queue, dynamic programming and greedy

### 5.8 Binary min-heap (`heap.MinHeap`): a supporting data structure

The heap is a **data structure**, not one of the algorithms the game is graded on. It is the priority queue that Dijkstra, A\*, Prim, Heap Sort, top-k, greedy and the event scheduler are built on. It is written by hand because the rules forbid `heapq` in `algorithms/`.

- **Array layout.** Entry i has children 2i + 1 and 2i + 2. `push` appends and sifts up; `pop` moves the last entry to the root and sifts down. Both are O(log n), since the tree has height ⌊log₂ n⌋.
- **Order.** Entries compare by `key(item)` (or a comparator), then by an insertion sequence number. Equal keys therefore leave in the order they arrived, which makes every run repeatable.
- **Heapify.** `heapify(items)` sifts down from the last parent to the root. It is O(n) rather than O(n log n), because most entries sit near the bottom and sift only a short way.
- **Lazy cancel.** `push` returns a handle; `cancel(handle)` only marks it, in O(1). A cancelled entry stays in the array until it reaches the root, where `pop` and `peek` throw it away. Pop is therefore O(log n) amortized: each cancelled entry is thrown away once.

**Lazy deletion trade-off.** It is simple and cancel is O(1), but cancelled entries keep their memory and are still sifted until they surface. Experiment 4 measures this: with half the events cancelled, comparisons per live pop double, from 21.7 to 44.1 at n = 10,000, while total pop time barely changes (section 8.4). The alternative, an index map with true removal, would make every sift update positions. Cancels are rare in a race (a cancelled event, or an effect ended early), so lazy deletion is the better fit.

### 5.9 Event scheduler (`engine/scheduler.EventScheduler`)

The scheduler is a MinHeap of race events keyed by (trigger time, priority, insertion sequence), with priorities from section 4.4.

```
schedule(event):
    if the target road or vertex is missing or the wrong type: reject with a reason
    push(event)
    if event has a duration: push(expiry at trigger_time + duration)
process_due(now):
    batch = {}
    while heap not empty and peek().trigger_time <= now:
        e = pop(); apply e through the effect resolver; publish its bus event
        add e's road or vertex to batch
    return batch
```

**Correctness.** The heap always returns the smallest (time, priority, sequence) key, and no two keys are equal because the sequence is unique. So events come out in exactly the order of a sort on that key; Experiment 4 checks this against a sort on 20 configurations. An expiry is pushed when its event is scheduled, so a 20 s spill ends 20 s after it starts even if many other events arrive in between.

**Complexity.** Schedule O(log n); `process_due` O(k log n) for k due events; cancel O(1) plus the effect removal. The batch lets the engine re-plan each car once per tick, not once per event.

### 5.10 Refuelling DP (`refuel.plan_refuel`)

**Problem.** A route visits stops 0 … m. Leg j, from stop j to j + 1, needs d[j] whole fuel units. Some stops sell fuel, at most P units per stop and never past the tank capacity C, and every stop that buys costs the same stop time. Find the purchases that reach the last stop with the least total stop time.

**State.** dp[j][f] = least stop time to arrive at stop j holding exactly f units (0 ≤ f ≤ C). Start: dp[0][start fuel] = 0, every other cell ∞.

```
for j in 0 … m−1:
    for every f with dp[j][f] < ∞:
        most = min(C − f, P) if stop j sells fuel else 0
        for a in max(0, d[j] − f) … most:
            time = dp[j][f] + (stop_time if a > 0 else 0)
            dp[j+1][f + a − d[j]] = min(dp[j+1][f + a − d[j]], time)
answer: least dp[m][f]; ties keep the most fuel left. Follow the stored choices back for the purchases.
```

**Correctness.** The only thing the future depends on is where the car is and how much fuel it holds, so (j, f) is a complete state and any optimal plan is an optimal plan to some (j, f) followed by an optimal plan from it (optimal substructure). The lower purchase bound d[j] − f makes every transition leave the car able to drive the leg, so the tank never goes below 0. If no cell in the last row is finite, the plan is reported infeasible with the first stop no plan reaches.

**Complexity.** There are (m + 1)(C + 1) states. In the straightforward version, a state can try up to C + 1 purchase amounts, which gives the spec's bound of O(m · C²) time. Our rules cap one purchase at P = 40 units (`max_purchase`), so a state tries at most P + 1 amounts, and the time is O(m · C · P). With C = 100 and P = 40 that is about 2.5 times less work than the C² bound. Space is O(m · C) for the table and the stored choices.

**Unreachable states.** Most cells are never reached. The car starts with one exact fuel level, and each leg only moves it down by d[j] or up by a purchase. A cell still at ∞ is unreachable, and the loop skips it without trying any purchase. So the real work is the number of reachable cells times the purchase choices, often well under the bound.

**The fuel unit.** Fuel is counted in whole units, rounded up per edge (section 4.4), so C = 100 gives 101 states per stop. Counting in tenths would make C = 1,000 and P = 400: ten times the states and ten times the purchase choices per state, about 100× the work. Experiment 3 measures 39× to 94× (some states are unreachable): a 40-stop plan takes 6 ms in whole units and 0.48 s in tenths. Whole units keep the planner fast enough to run mid-race. Rounding each edge up costs at most one unit per edge, and always in the safe direction.

### 5.11 0/1 knapsack DP (`knapsack.dp_knapsack`)

**Problem.** n items with whole-number cost cᵢ and benefit bᵢ, and a budget B. Choose a subset with total cost ≤ B and the largest total benefit.

**Recurrence.** T[i][w] = best benefit using the first i items with budget w:

  T[0][w] = 0; T[i][w] = max(T[i−1][w], T[i−1][w − cᵢ] + bᵢ if cᵢ ≤ w).

The rows are filled top to bottom. The trace-back walks up from T[n][B]: if T[i][w] ≠ T[i−1][w], item i was taken and w drops by cᵢ.

```
dp_knapsack(items, B):
    T[0][w] = 0 for every w in 0 … B
    for i in 1 … n:
        for w in 0 … B:
            T[i][w] = T[i−1][w]                                   # skip item i
            if cᵢ <= w and T[i−1][w − cᵢ] + bᵢ > T[i][w]:
                T[i][w] = T[i−1][w − cᵢ] + bᵢ                     # take item i
    chosen = []; w = B
    for i in n … 1:                                               # reconstruction
        if T[i][w] != T[i−1][w]: chosen.add(item i); w = w − cᵢ
    return T[n][B], chosen in input order
```

**Correctness.** By induction on i: an optimal subset of the first i items either leaves item i out, scoring T[i−1][w], or takes it and fills the rest of the budget optimally, scoring T[i−1][w − cᵢ] + bᵢ. The maximum of the two is therefore optimal. Tests check the DP against brute force over all 2ⁿ subsets for n ≤ 15, and Experiment 3 for n = 20.

**Complexity.** O(n · B) time and space. This is **pseudo-polynomial**: B is a number in the input, written in log B digits, so the running time is exponential in the input's length. Experiment 3 shows each 10× in B costing about 10× time at fixed n.

**The scalar cost and why it is defensible.** In the game, the items are optional pickups and the budget is detour time (section 6). Cost is the extra time of an out-and-back detour, in tenths of a second; benefit is also time: the seconds a nitro saves, or the fuel shortfall a stop covers, converted at the route's seconds per fuel unit. Cost and benefit share a unit, so "benefit greater than cost" means the detour wins time, and pickups that lose time are dropped before the DP. Out-and-back detours from different points on the route add up exactly, and the planner keeps at most one station (one stop covers the shortfall) and one nitro per free charge slot. So the items are independent and the benefits really add, which the 0/1 knapsack model assumes. Tenths of a second keep B at 300 for a 30 s budget, so the DP is instant.

### 5.12 Greedy pick (`knapsack.greedy_knapsack`)

Greedy pushes every item with positive benefit into a MinHeap ordered by benefit/cost, best first. Free items come first, and ties go to the lower id. It then takes each item that still fits. The ratios are compared as exact fractions, so float rounding never reorders them. Time O(n log n).

```
greedy_knapsack(items, B):
    heap = MinHeap ordered by key(item)
    for item in items:
        if item.benefit > 0: heap.push(item)          # zero-benefit items are dropped
    left = B; taken = {}
    while heap not empty:
        item = heap.pop()
        if item.cost <= left: taken.add(item); left = left − item.cost
    return total benefit of taken, taken in input order
key(item) = (0, 0, id) if cost = 0                    # free items first
            (1, −benefit/cost, id) otherwise          # best ratio, then lower id
```

**It is not optimal.** Two team counterexamples:

- Items (cost 6, benefit 7), (5, 5), (5, 5) with B = 10. Greedy takes the best ratio (7/6), after which nothing else fits: benefit 7. The DP takes the two 5s: benefit 10.
- Items (1, 2) and (50, 60) with B = 50. Greedy takes the tiny item (ratio 2) and blocks the large one: benefit 2. The DP takes the large one: benefit 60.

Greedy is optimal for the fractional knapsack, where an item can be cut, but not for 0/1. The pickup panel (G) shows the DP's and greedy's picks in two columns, so the player can see when they differ.
