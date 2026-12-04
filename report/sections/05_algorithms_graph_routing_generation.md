## 5. Algorithm design: graph, routing and generation

Each algorithm has one implementation in `src/srace/algorithms/`. The game, the Algorithm Lab, the tests and the experiments all call the same function. Each one takes optional `counters` and `tracer` arguments; when both are absent, they cost one check per step.

### 5.1 Breadth-first search (`traversal.bfs`)

```
BFS(G, s, t):
    dist[s] = 0; parent[s] = none; Q = [s]
    while Q not empty:
        v = Q.pop_front()
        if v == t: stop
        for each open edge (v, w):
            if w not in dist:
                dist[w] = dist[v] + 1; parent[w] = v; Q.push_back(w)
```

**Correctness.** The queue holds vertices in non-decreasing order of `dist`, and at most two distinct values at a time. So each vertex is first discovered along a path with the fewest edges. BFS ignores road length, which is why it is used for reachability, not for the best route. On S–T (one long road) versus S–A–B–T (three short roads), BFS picks S–T. Dijkstra picks whichever is cheaper.

**Complexity.** Each vertex is queued once and each edge examined at most twice: O(V + E) time, O(V) space.

**Gameplay use.** Track Explorer reachability, and the validator check that each checkpoint can reach the next.

### 5.2 Depth-first search (`traversal.dfs`, `components`, `find_cycle`, `dead_ends`, `bounded_simple_paths`, `bridges`)

DFS uses an explicit stack, so generated graphs never hit Python's recursion limit. Each stack frame holds a vertex, the road it arrived on and its next unexplored exit. DFS records discovery and finish times. An edge to a vertex that is still on the stack is a **back edge** and closes a cycle. Turning straight back along the road you arrived on is not counted as one.

```
DFS(G, s):
    discover(s); stack = [(s, no road, open exits of s)]
    while stack not empty:
        (v, in_road, exits) = top of stack
        if no exits left: pop; finish[v] = clock++; continue
        (e, w) = next exit of v
        if w not discovered:
            discover(w); parent[w] = v; push (w, e, open exits of w)
        else if w not finished and e != in_road:
            record back edge (e, v, w)          # w is on the stack: a cycle
discover(v): disc[v] = clock++
```

The other DFS functions reuse this loop:

- `find_cycle` runs DFS from each undiscovered vertex and stops at the first back edge.
- `components` runs the same stack search with one-way directions ignored, once from each vertex not yet seen. Each run collects one component.
- `dead_ends` runs two stack searches over moves (road, arrival vertex) instead of vertices, as described below.
- `bounded_simple_paths` keeps the stack but un-marks a vertex when it is popped, so a vertex can appear on many paths but only once on each.

- **Cycle.** `find_cycle` follows parent links from the back edge's tail up to its head. A back edge exists exactly when the drivable graph has a cycle.
- **Dead ends.** A car may not U-turn on a road. A *move* (edge, arrival vertex) is *good* if the car can still reach the finish from it. Good moves are found by an iterative DFS on the reversed move graph, starting from every arrival at the finish. A non-mandatory vertex is a dead end if a car can reach it but every way of arriving there is bad. This correctly flags both ends of a two-vertex spur, which a plain reachability test would miss. Time O(E · Δ), where Δ is the maximum degree.
- **Bounded paths.** `bounded_simple_paths(s, t, max_paths = 20, max_len = 40)` lists simple paths in DFS order. Listing all paths is exponential. The two caps limit the *output*, but not the work: before the DFS finds its few paths, it can explore exponentially many dead branches. On City Grid, finding 4 paths from vertex 5 to vertex 31 examined 34 million edges (about 25 s). An optional `max_steps` cap stops the search after that many edge checks, so the time is O(max_steps). The Track Explorer passes 10,000 (`config/ui.json`), about 10 ms. That covers the hardest pair on the other circuits (7,431 checks on Generated), and on City it returns the paths found so far. The validator runs without this cap, since it must not miss an alternative route.
- **Alternative route.** Start and finish are the same vertex (section 4.1), so a lap is not a simple path. We define the route over the legs: a route is start → checkpoint 1 → … → checkpoint n → finish, where each leg is a simple path of at most `max_len` = 40 edges. An *alternative route* is such a route that differs from the selected main route by at least one edge. The validator searches each leg with `bounded_simple_paths(here, target, max_paths = 2, max_len = 40)` and accepts the circuit if some leg has 2 paths (section 9). The Track Explorer lists up to 20 paths of at most 40 edges between two picked vertices and shows the first one that differs from every preset's optimum.
- **Bridges.** Iterative DFS low-link: tree edge (p, c) is a bridge if low[c] > disc[p]. The generator never places an obstacle on a bridge.

**Complexity.** dfs, components, find_cycle and bridges are O(V + E) time and O(V) space.

### 5.3 Dijkstra (`shortest_path.dijkstra`)

```
Dijkstra(G, s, t, cost):
    best[s] = 0; heap = {(0, s)}
    while heap not empty:
        (d, v) = heap.pop_min()
        if v closed: continue            # stale entry (lazy deletion)
        close v; if v == t: stop
        for each open edge e = (v, w), w not closed:
            if best[v] + cost(e) < best[w]:
                best[w] = best[v] + cost(e); parent[w] = e; heap.push((best[w], w))
```

**Correctness.** All costs are non-negative, and a property test checks this on random graphs. When v is popped, every other route to v must leave the closed set through a vertex whose cost is at least d, so best[v] is final. Heap keys are `(cost, vertex_id)`, so equal-cost routes come out the same every run. Stale entries are skipped rather than removed (lazy deletion). This is simple, but an outdated entry keeps using memory until it reaches the top. Zero-weight edges are allowed.

**Complexity.** Each relaxation pushes once, so there are O(E) pushes and pops on a binary heap: O((V + E) log V) time, O(V + E) space for the heap including stale entries. The heap is `algorithms/heap.MinHeap`, a data structure, not one of the graded algorithms.

### 5.4 A* (`shortest_path.astar`)

A* is Dijkstra with heap key `g(v) + h(v)`, where h(v) = k · euclid(v, target).

```
AStar(G, s, t, cost, h):
    g[s] = 0; heap = {(h(s), s)}
    while heap not empty:
        (f, v) = heap.pop_min()
        if v closed: continue            # stale entry
        close v; if v == t: stop
        for each open edge e = (v, w), w not closed:
            if g[v] + cost(e) < g[w]:
                g[w] = g[v] + cost(e); parent[w] = e; heap.push((g[w] + h(w), w))
```

**Admissible.** For every edge, cost(e) ≥ base_cost(e) ≥ k · euclid(u, v), by the definition of k (race effects only raise costs). Along any path, the straight-line distances add up to at least euclid(v, target), so h never overestimates.

**Consistent.** h(u) = k · euclid(u, t) ≤ k · euclid(u, v) + k · euclid(v, t) ≤ cost(u, v) + h(v), by the triangle inequality. So f never decreases along a path, and when a vertex is closed its g is already the cheapest. **A closed vertex is never reopened**: the implementation relies on this and skips closed vertices, both when popping and when relaxing. Consistency is the property that makes this safe. A heuristic that is admissible but not consistent can close a vertex too early, with a g that a later path beats. A* would then have to reopen that vertex, and our implementation does not support reopening. Every heuristic we pass is built by `make_heuristic` from the k above, so it is always consistent.

**Equal costs.** The unit tests check Dijkstra and A* against a Bellman-Ford oracle on 500 seeded random graphs. Experiment 2 found equal costs on all 320 queries.

**Complexity.** O((V + E) log V) worst case, the same as Dijkstra (h = 0 is Dijkstra). In practice it expands 10–63% fewer vertices (Experiment 2).

### 5.5 Checkpoint-aware routing (`routing.plan_route`)

```
plan_route(G, racer, preset):
    targets = checkpoints still due this lap + [lap line]
    repeat for every lap after this one: targets += all checkpoints + [lap line]
    here = racer's current vertex; cache = {}
    for target in targets:
        if (here, target) not in cache:
            cache[(here, target)] = AStar(G, here, target, preset cost, h for target)
        leg = cache[(here, target)]
        if leg not found: return infeasible, "no open route from here to target"
        append leg to plan; total += leg cost; here = target
    return plan
```

The route is a list of legs: current vertex → next checkpoint → … → lap boundary, then whole laps. Each leg is one A* search (or Dijkstra), and identical legs are reused across laps. Racers must pass checkpoints in order, so the best route is exactly the best leg routes joined together. A missed checkpoint can't be skipped, because every leg must end on it. If a leg is unreachable, the planner returns `is_feasible = False` with the reason; it never raises. `needs_replan` tells the engine to replan when a blocked or re-costed edge lies on the remaining route.

### 5.6 Prim's minimum spanning tree (`mst.prim`)

```
Prim(vertices, candidates):
    for each root not yet in the tree:
        add root; push its candidate edges as (length, id)
        while heap not empty:
            e = heap.pop_min()
            if both ends in tree: reject (would close a cycle)
            else accept e; add the outside end; push its edges
```

**Correctness.** By the cut property, the cheapest edge leaving the current tree is in some minimum spanning tree. A test checks Prim against a Kruskal oracle on random inputs. Restarting from unreached vertices turns a disconnected input into a forest.

**Complexity.** O(E log E) time, O(V + E) space.

**Why an MST alone isn't a playable track.** A tree has no cycles, so there are no alternative routes, no laps and no shortcuts. The generator therefore adds 20–30% extra roads and 2 shortcuts on top.

### 5.7 Backtracking placement (`backtracking.place`)

The generator places items in three searches. Each search tries a choice, checks the pruning rules, goes deeper, and undoes the choice if nothing below it fits.

1. **Checkpoints.** Choose the next checkpoint among vertices 2–3 edges from the previous one. *Prune:* the vertex is already used or reserved as a dead end. *Prune:* the last checkpoint has no way back to start.
2. **Fuel stations.** Find the first run of 3 consecutive legs with no station (counting the wrap into the next lap), and try only the route vertices in that run. *Prune:* the run has no free vertex. Any valid placement must cover that run, so restricting the choice there loses no solutions.
3. **Obstacles.** Choose a combination of edges, where each level only looks at edges after the previous pick. *Prune:* the edge is a bridge or a shortcut (an obstacle there could cut off part of the track). *Prune:* it shares a junction with another obstacle (they must be at least 2 edges apart).

Each rule only removes choices that would break a hard constraint, so pruning never loses a valid placement.

The checkpoint search shows the pattern; the station and obstacle searches follow it with their own candidates and rules.

```
place_checkpoints(chosen):
    if len(chosen) == checkpoint_count:
        if start reachable from last checkpoint (BFS): return chosen
        reject "no way back to start"; return fail
    here = last of chosen, or start
    for c in shuffled vertices 2–3 edges from here (BFS):
        if step budget spent: return fail
        if c is start, used or reserved: reject "vertex already used"; continue
        chosen.append(c)                          # try
        if place_checkpoints(chosen) succeeds: return chosen
        chosen.pop()                              # undo
    return fail
```

**Complexity.** Exponential in the worst case, about b^d for d placements with b candidates each. A step budget (`max_steps` in `config/generator.json`) caps the work. If the budget runs out, the generator records a rejection and tries a new layout. Every rejected choice is traced with the name of its rule, so the Lab can show it.
