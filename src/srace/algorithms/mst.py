"""Prim's minimum spanning tree, the backbone of every generated circuit.
Lazy Prim on the shared MinHeap, keyed by (length, edge id) so equal lengths tie by id."""

from srace.algorithms.heap import MinHeap
from srace.core.graph import Edge
from srace.core.instrumentation import Counters, Tracer, record


def edges_by_vertex(vertices: list[int], candidate_edges: list[Edge]) -> dict[int, list[Edge]]:
    touching: dict[int, list[Edge]] = {}

    for vertex_id in vertices:
        touching[vertex_id] = []

    for edge in candidate_edges:
        touching[edge.u].append(edge)
        touching[edge.v].append(edge)

    return touching


def prim(
    vertices: list[int],
    candidate_edges: list[Edge],
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> list[Edge]:
    """Minimum spanning forest by edge distance, direction ignored, grown from vertices[0].
    Time O(E log E), space O(V+E)."""
    touching = edges_by_vertex(vertices, candidate_edges)
    in_tree: set[int] = set()
    tree: list[Edge] = []

    # Restarting from each unreached vertex turns a disconnected input into a forest.
    for root in vertices:
        if root not in in_tree:
            grow_tree(root, touching, in_tree, tree, counters, tracer)

    return tree


def grow_tree(
    root: int,
    touching: dict[int, list[Edge]],
    in_tree: set[int],
    tree: list[Edge],
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    frontier = MinHeap(counters=counters, tracer=tracer)
    add_vertex(root, touching, in_tree, frontier, counters, tracer)

    while not frontier.is_empty():
        _length, _edge_id, edge = frontier.pop()
        outside = outside_vertex(edge, in_tree)

        # Both ends already joined: this edge would close a cycle.
        if outside is None:
            if tracer is not None:
                record("visit", {"edge": edge.id, "action": "reject"}, None, tracer)
            continue

        tree.append(edge)
        if tracer is not None:
            record("visit", {"edge": edge.id, "action": "accept"}, None, tracer)

        add_vertex(outside, touching, in_tree, frontier, counters, tracer)


def outside_vertex(edge: Edge, in_tree: set[int]) -> int | None:
    if edge.u not in in_tree:
        return edge.u

    if edge.v not in in_tree:
        return edge.v

    return None


def add_vertex(
    vertex_id: int,
    touching: dict[int, list[Edge]],
    in_tree: set[int],
    frontier: MinHeap,
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    in_tree.add(vertex_id)

    if counters is not None or tracer is not None:
        record("enqueue", {"vertex": vertex_id}, counters, tracer)

    for edge in touching[vertex_id]:
        if edge.other(vertex_id) not in in_tree:
            frontier.push((edge.distance, edge.id, edge))
