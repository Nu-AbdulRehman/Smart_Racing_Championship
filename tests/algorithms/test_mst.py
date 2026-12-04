import random

from hypothesis import given, settings
from hypothesis import strategies as st

from srace.algorithms.mst import prim
from srace.core.graph import Edge
from srace.core.instrumentation import Tracer


def kruskal_weight(vertex_count: int, edges: list[Edge]) -> tuple[float, int]:
    parent = list(range(vertex_count))

    def root(vertex: int) -> int:
        while parent[vertex] != vertex:
            vertex = parent[vertex]
        return vertex

    total = 0.0
    used = 0
    for edge in sorted(edges, key=lambda edge: (edge.distance, edge.id)):
        if root(edge.u) != root(edge.v):
            parent[root(edge.u)] = root(edge.v)
            total += edge.distance
            used += 1

    return total, used


def random_edges(seed: int, vertex_count: int, edge_count: int) -> list[Edge]:
    rng = random.Random(seed)
    edges = []

    for edge_id in range(edge_count):
        u = rng.randrange(vertex_count)
        v = rng.randrange(vertex_count)
        length = float(rng.randint(1, 20))
        edges.append(Edge(edge_id, u, v, length, length, 0))

    return edges


@settings(max_examples=200, deadline=None)
@given(st.integers(0, 10_000), st.integers(1, 12), st.integers(0, 30))
def test_prim_matches_kruskal_weight_and_size(seed, vertex_count, edge_count):
    edges = random_edges(seed, vertex_count, edge_count)
    tree = prim(list(range(vertex_count)), edges)

    expected_weight, expected_size = kruskal_weight(vertex_count, edges)
    total = 0.0
    for edge in tree:
        total += edge.distance

    assert len(tree) == expected_size
    assert total == expected_weight


def test_equal_lengths_tie_by_edge_id():
    edges = [Edge(0, 0, 1, 5.0, 5.0, 0), Edge(1, 0, 1, 5.0, 5.0, 0), Edge(2, 1, 2, 5.0, 5.0, 0)]

    assert [edge.id for edge in prim([0, 1, 2], edges)] == [0, 2]


def test_tracer_marks_rejected_cycle_edges():
    edges = [Edge(0, 0, 1, 1.0, 1.0, 0), Edge(1, 1, 2, 1.0, 1.0, 0), Edge(2, 0, 2, 3.0, 3.0, 0)]
    tracer = Tracer()
    prim([0, 1, 2], edges, tracer=tracer)

    actions = []
    for step in tracer.steps:
        if step.kind == "visit":
            actions.append((step.payload["edge"], step.payload["action"]))

    assert actions == [(0, "accept"), (1, "accept"), (2, "reject")]
