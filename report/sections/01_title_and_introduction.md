# Smart Racing Championship

**Design and Analysis of Algorithms: course project report**

| Member | Name | Roll No. |
| --- | --- | --- |
| Member 1 | Demidoga | 24I-XXXX |
| Member 2 | MTH99910 | 24I-YYYY |
| Member 3 | Nu-Abdul Rehman | 24I-ZZZZ |

Section: `[SECTION]`

---

## 2. Introduction

Smart Racing Championship is a 2D top-down racing game written in Python 3.11 with pygame-ce. Cars do not steer with physics. They drive along the roads of a graph, so every decision in a race is an algorithmic one: which road to take, when to refuel, which pickups to carry, how to react when a road closes, and who leads the championship.

Twelve algorithms drive the game:

| Area | Algorithms | Where they run |
| --- | --- | --- |
| Traversal | BFS, DFS | Reachability, cycles, dead ends, bridges, track validation |
| Shortest paths | Dijkstra, A* | Route planning and rerouting for the player and the opponents |
| Resources | DP (0/1 knapsack, refuelling), Greedy | Pickup choice, refuel stops, the greedy comparison |
| Generation | Prim (MST), Backtracking | The procedural track generator and item placement |
| Events | Min-heap priority queue | The race event scheduler, Dijkstra, A*, Prim, top-k |
| Ranking | Merge Sort, Quick Sort, Heap Sort | Championship standings and the dashboard sort switch |

Each algorithm is written by hand once, in `src/srace/algorithms/`. The game, the Algorithm Lab, the tests and the experiments all call the same function. No library shortcut (`heapq`, `sorted()`, `list.sort()`, `bisect`, `networkx`) is used inside that package. A test scans its imports and calls to enforce this.

The min-heap is a supporting data structure rather than an algorithm in its own right. It is listed because the event scheduler, Dijkstra, A*, Prim, Heap Sort and top-k all depend on it.

**Goals.** The project has three aims:

1. Use every algorithm for a real gameplay decision, not as a demo beside the game.
2. Make each algorithm visible. The Algorithm Lab replays the exact steps a function took on the current circuit, with live counters and the matching pseudocode line.
3. Measure each algorithm against its stated complexity, with a shared benchmark harness and seeded inputs.

**Report outline.** Section 3 describes the architecture and the game flow. Section 4 covers the graph model, the cost function and the rules. Section 5 gives each algorithm's pseudocode, correctness argument and complexity. Section 6 shows where each one runs during play. Sections 7 and 8 cover testing and experiments. Section 9 discusses the advanced challenges and limitations, and section 10 concludes.
