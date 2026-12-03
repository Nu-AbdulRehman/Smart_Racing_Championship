"""Pseudocode shown in the Algorithm Lab and the line each trace step kind lights up.
Lines are plain text; LINE_FOR_KIND maps a step kind to a line index per algorithm."""

PSEUDOCODE = {
    "bfs": [
        "BFS(G, s)",
        "  depth[s] = 0; queue = [s]",
        "  while queue is not empty",
        "    u = queue.pop_front()",
        "    for each open edge (u, v)",
        "      if v not seen: depth[v] = depth[u] + 1",
        "        queue.push_back(v)",
    ],
    "dfs": [
        "DFS(G, s)",
        "  discover(s); stack = [s]",
        "  while stack is not empty",
        "    u = stack.top()",
        "    if u has an unexplored exit (u, v)",
        "      if v not seen: discover(v); stack.push(v)",
        "      else if v on stack: back edge (cycle)",
        "    else: finish(u); stack.pop()",
    ],
    "dijkstra": [
        "DIJKSTRA(G, s, t, cost)",
        "  g[s] = 0; heap.push((0, s))",
        "  while heap is not empty",
        "    (d, u) = heap.pop(); skip if stale",
        "    settle u; stop if u == t",
        "    for each open edge (u, v)",
        "      if g[u] + cost(e) < g[v]",
        "        g[v] = g[u] + cost(e)",
        "        heap.push((g[v], v))",
    ],
    "astar": [
        "A*(G, s, t, cost, h)",
        "  g[s] = 0; heap.push((h(s), s))",
        "  while heap is not empty",
        "    (f, u) = heap.pop(); skip if stale",
        "    close u; stop if u == t",
        "    for each open edge (u, v)",
        "      if g[u] + cost(e) < g[v]",
        "        g[v] = g[u] + cost(e)",
        "        heap.push((g[v] + h(v), v))",
    ],
    "dp_knapsack": [
        "KNAPSACK(items, B)",
        "  T[0][b] = 0 for every b",
        "  for i = 1..n, b = 0..B",
        "    T[i][b] = T[i-1][b]",
        "    if cost(i) <= b: T[i][b] = max(T[i][b],",
        "                  T[i-1][b - cost(i)] + benefit(i))",
        "  walk back from T[n][B]: take i if T[i][b] != T[i-1][b]",
    ],
    "refuel": [
        "REFUEL(stops, d, C, f0)",
        "  dp[0][f0] = 0; every other state = infinity",
        "  for each stop j and fuel f with dp[j][f] finite",
        "    for a = 0..min(C - f, cap) (a = 0 if no station)",
        "      f' = f + a - d[j]; if f' >= 0:",
        "        dp[j+1][f'] = min(itself, dp[j][f] + stop time if a > 0)",
        "  answer = min over f of dp[m][f]",
    ],
    "greedy": [
        "GREEDY(items, B)",
        "  order items by benefit / cost, best first",
        "  for each item in that order",
        "    if cost(item) <= budget left: take it",
    ],
    "backtracking": [
        "PLACE(graph, rules)",
        "  choose the next checkpoint / station / obstacle",
        "  for each candidate in order",
        "    try candidate",
        "    if a rule is broken: reject and try the next",
        "    recurse; on failure undo and backtrack",
    ],
    "prim": [
        "PRIM(V, E)",
        "  add root to tree; push its edges",
        "  while heap is not empty",
        "    e = heap.pop()  (shortest frontier edge)",
        "    if e joins the tree to a new vertex: accept",
        "    else reject (both ends already in tree)",
    ],
    "heap": [
        "MIN-HEAP",
        "  push(x): append x; sift up while smaller than parent",
        "  compare child with parent",
        "  swap child and parent",
        "  pop(): take root; move last to root; sift down",
    ],
    "merge_sort": [
        "MERGE-SORT(A, cmp)",
        "  width = 1",
        "  while width < n",
        "    merge neighbouring runs of size width",
        "      compare heads of both runs",
        "      write the better head to the output",
        "    width = 2 * width",
    ],
    "quick_sort": [
        "QUICK-SORT(A, lo, hi, cmp)",
        "  pivot = median of A[lo], A[mid], A[hi]",
        "  3-way partition: less | equal | greater",
        "    compare A[i] with pivot",
        "    swap into its region",
        "  sort less and greater parts (equal part is done)",
    ],
    "heap_sort": [
        "HEAP-SORT(A, cmp)",
        "  heapify A bottom-up",
        "    compare a node with its children",
        "    swap with the better child",
        "  repeat n times: output heap.pop()",
    ],
    "top_k": [
        "TOP-K(records, k, cmp)",
        "  heap of size k with the worst kept on top",
        "  for each incoming record r",
        "    if heap has < k items: push r",
        "    else if r beats heap top: pop top, push r",
        "  pop all, reverse: best first",
    ],
}

LINE_FOR_KIND = {
    "bfs": {"enqueue": 6, "visit": 3},
    "dfs": {"visit": 5, "enqueue": 5},
    "dijkstra": {"heap_push": 8, "heap_pop": 3, "visit": 4, "relax": 7},
    "astar": {"heap_push": 8, "heap_pop": 3, "visit": 4, "relax": 7},
    "dp_knapsack": {"dp_cell": 4, "visit": 6},
    "refuel": {"dp_cell": 5},
    "greedy": {"heap_push": 1, "heap_pop": 1, "compare": 1, "swap": 1, "visit": 3},
    "backtracking": {"visit": 3},
    "prim": {"enqueue": 1, "heap_push": 1, "heap_pop": 3, "visit": 4},
    "heap": {"heap_push": 1, "compare": 2, "swap": 3, "heap_pop": 4},
    "merge_sort": {"compare": 4, "write": 5},
    "quick_sort": {"pivot": 1, "partition": 2, "compare": 3, "swap": 4},
    "heap_sort": {"compare": 2, "swap": 3, "heap_pop": 4},
    "top_k": {"heap_push": 3, "compare": 4, "swap": 4, "heap_pop": 5},
}


def active_line(algorithm: str, kind: str, payload: object) -> int:
    """Line to highlight for one step; a few kinds depend on the payload."""
    if algorithm == "backtracking" and isinstance(payload, dict):
        if payload.get("action") == "reject":
            return 4

    if algorithm == "prim" and isinstance(payload, dict) and payload.get("action") == "reject":
        return 5

    return LINE_FOR_KIND[algorithm].get(kind, 0)
