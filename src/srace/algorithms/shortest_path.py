"""Dijkstra and A* on the shared MinHeap, cheapest path under any non-negative edge cost.
Heap key is (priority, vertex_id), so equal-cost paths come out the same every run."""

import math
from collections.abc import Callable
from dataclasses import dataclass, field

from srace.algorithms.heap import MinHeap
from srace.core.graph import Edge, Graph
from srace.core.instrumentation import Counters, Tracer, record

CostFn = Callable[[Edge], float]
Heuristic = Callable[[int], float]


@dataclass(slots=True)
class PathResult:
    """path_edges is empty and cost is infinity when the target cannot be reached."""

    path_edges: list[int]
    cost: float
    expanded: int
    relaxed: int
    heap_ops: int
    path_vertices: list[int] = field(default_factory=list)
    is_found: bool = False
    distances: dict[int, float] = field(default_factory=dict)


@dataclass(slots=True)
class SearchState:
    best: dict[int, float]
    parent: dict[int, int | None]
    parent_edge: dict[int, int | None]
    closed: set[int]
    heap: MinHeap
    result: PathResult


def zero_heuristic(vertex_id: int) -> float:
    return 0.0


def make_heuristic(g: Graph, target: int, k: float) -> Heuristic:
    """h(v) = k * straight-line distance to target; consistent when k comes from astar_ratio."""
    goal = g.vertices[target]

    def straight_line_bound(vertex_id: int) -> float:
        vertex = g.vertices[vertex_id]
        return k * math.hypot(goal.x - vertex.x, goal.y - vertex.y)

    return straight_line_bound


def dijkstra(
    g: Graph,
    src: int,
    dst: int | None,
    cost_fn: CostFn,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> PathResult:
    """Cheapest path from src to dst over open edges; dst None settles every vertex.
    Time O((V+E) log V), space O(V)."""
    return best_first_search(g, src, dst, cost_fn, zero_heuristic, counters, tracer)


def astar(
    g: Graph,
    src: int,
    dst: int,
    cost_fn: CostFn,
    h: Heuristic,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> PathResult:
    """Dijkstra guided by a consistent heuristic h, so no closed vertex is ever reopened.
    Time O((V+E) log V) worst case, space O(V)."""
    return best_first_search(g, src, dst, cost_fn, h, counters, tracer)


def best_first_search(
    g: Graph,
    src: int,
    dst: int | None,
    cost_fn: CostFn,
    h: Heuristic,
    counters: Counters | None,
    tracer: Tracer | None,
) -> PathResult:
    heap = MinHeap(counters=counters, tracer=tracer)
    result = PathResult([], math.inf, 0, 0, 0)
    state = SearchState({src: 0.0}, {src: None}, {src: None}, set(), heap, result)

    heap.push((h(src), src))
    result.heap_ops += 1

    while not heap.is_empty():
        _priority, vertex = heap.pop()
        result.heap_ops += 1

        # Lazy deletion: an older, dearer entry for a settled vertex is skipped.
        if vertex in state.closed:
            continue

        settle(state, vertex, h, counters, tracer)
        if vertex == dst:
            break

        relax_exits(g, state, vertex, cost_fn, h, counters, tracer)

    finish_result(state, dst)

    return result


def settle(
    state: SearchState,
    vertex: int,
    h: Heuristic,
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    state.closed.add(vertex)
    state.result.expanded += 1

    if counters is not None or tracer is not None:
        cost_so_far = state.best[vertex]
        payload = {"vertex": vertex, "g": cost_so_far, "h": h(vertex)}
        record("visit", payload, counters, tracer)


def relax_exits(
    g: Graph,
    state: SearchState,
    vertex: int,
    cost_fn: CostFn,
    h: Heuristic,
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    for edge, other in g.neighbors(vertex):
        if other in state.closed:
            continue

        candidate = state.best[vertex] + cost_fn(edge)
        if candidate >= state.best.get(other, math.inf):
            continue

        state.best[other] = candidate
        state.parent[other] = vertex
        state.parent_edge[other] = edge.id

        estimate = h(other)
        state.heap.push((candidate + estimate, other))
        state.result.heap_ops += 1
        state.result.relaxed += 1

        if counters is not None or tracer is not None:
            payload = {"edge": edge.id, "vertex": other, "g": candidate, "h": estimate}
            record("relax", payload, counters, tracer)


def finish_result(state: SearchState, dst: int | None) -> None:
    result = state.result
    result.distances = state.best

    if dst is None or dst not in state.closed:
        return

    vertices = []
    edges = []
    current: int | None = dst

    while current is not None:
        vertices.append(current)
        if state.parent_edge[current] is not None:
            edges.append(state.parent_edge[current])
        current = state.parent[current]

    vertices.reverse()
    edges.reverse()

    result.path_vertices = vertices
    result.path_edges = edges
    result.cost = state.best[dst]
    result.is_found = True
