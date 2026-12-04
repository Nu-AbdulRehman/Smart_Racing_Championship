import math
import random

import pytest

from srace.algorithms.shortest_path import astar, dijkstra, make_heuristic
from srace.core.cost import astar_ratio, load_presets, reference_values
from srace.core.graph import Edge, EdgeStatus, Graph, Vertex
from srace.core.instrumentation import Counters
from tests.algorithms.graph_helpers import build_graph, random_graph

BOOK = load_presets()
FUEL_FACTOR = 0.1


def distance_cost(edge: Edge) -> float:
    return edge.distance


def bellman_ford(graph: Graph, source: int, cost_fn) -> dict[int, float]:
    best = {vertex_id: math.inf for vertex_id in graph.vertices}
    best[source] = 0.0

    for _ in range(graph.vertex_count()):
        for vertex_id in graph.vertices:
            for edge, other in graph.neighbors(vertex_id):
                if best[vertex_id] + cost_fn(edge) < best[other]:
                    best[other] = best[vertex_id] + cost_fn(edge)

    return best


def path_cost(graph: Graph, source: int, path_edges: list[int], cost_fn) -> float:
    here = source
    total = 0.0

    for edge_id in path_edges:
        edge = graph.edges[edge_id]
        assert here in (edge.u, edge.v)
        assert not (edge.directed and here != edge.u)
        assert edge.status != EdgeStatus.BLOCKED

        total += cost_fn(edge)
        here = edge.other(here)

    return total


@pytest.mark.parametrize("seed", range(500))
def test_dijkstra_and_astar_match_bellman_ford(seed):
    rng = random.Random(seed)
    graph = random_graph(rng, rng.randint(1, 12), rng.randint(0, 30), rng.random() < 0.5)
    for edge in graph.edges.values():
        if rng.random() < 0.1:
            graph.set_edge_status(edge.id, EdgeStatus.BLOCKED)

    preset = rng.choice(list(BOOK.presets))
    model = BOOK.model(preset, reference_values(graph, BOOK.terms), FUEL_FACTOR)
    cost_fn = model.cost_fn(graph)
    source = rng.randrange(graph.vertex_count())
    target = rng.randrange(graph.vertex_count())

    expected = bellman_ford(graph, source, cost_fn)[target]
    plain = dijkstra(graph, source, target, cost_fn)
    heuristic = make_heuristic(graph, target, astar_ratio(graph, model))
    guided = astar(graph, source, target, cost_fn, heuristic)

    for result in (plain, guided):
        assert result.is_found == math.isfinite(expected)
        if result.is_found:
            assert result.cost == pytest.approx(expected)
            assert path_cost(graph, source, result.path_edges, cost_fn) == pytest.approx(expected)


def test_source_equals_target():
    graph = build_graph(3, [(0, 1), (1, 2)])
    result = dijkstra(graph, 1, 1, distance_cost)

    assert result.is_found and result.cost == 0.0 and result.path_edges == []
    assert result.path_vertices == [1]


def test_unreachable_target():
    graph = build_graph(3, [(0, 1)])
    result = dijkstra(graph, 0, 2, distance_cost)

    assert not result.is_found
    assert result.cost == math.inf and result.path_edges == []


def test_blocked_edge_forces_the_long_way_and_reopening_restores_it():
    graph = build_graph(3, [(0, 2, 3.0), (0, 1, 2.0), (1, 2, 2.0)])
    assert dijkstra(graph, 0, 2, distance_cost).path_edges == [0]

    graph.set_edge_status(0, EdgeStatus.BLOCKED)
    assert dijkstra(graph, 0, 2, distance_cost).path_edges == [1, 2]

    graph.set_edge_status(0, EdgeStatus.OPEN)
    assert dijkstra(graph, 0, 2, distance_cost).path_edges == [0]


def test_equal_cost_paths_are_deterministic():
    graph = build_graph(4, [(0, 1, 2.0), (0, 2, 2.0), (1, 3, 2.0), (2, 3, 2.0)])
    first = dijkstra(graph, 0, 3, distance_cost)

    for _ in range(5):
        assert dijkstra(graph, 0, 3, distance_cost).path_edges == first.path_edges


def test_zero_weight_edges_are_allowed():
    graph = build_graph(3, [(0, 1), (1, 2), (0, 2)])
    costs = {0: 0.0, 1: 0.0, 2: 1.0}
    result = dijkstra(graph, 0, 2, lambda edge: costs[edge.id])

    assert result.cost == 0.0 and result.path_edges == [0, 1]


def test_long_route():
    count = 3000
    graph = Graph()
    for vertex_id in range(count):
        graph.add_vertex(Vertex(vertex_id, float(vertex_id), 0.0))
    for edge_id in range(count - 1):
        graph.add_edge(Edge(edge_id, edge_id, edge_id + 1, 1.0, 1.0, 1))

    result = astar(graph, 0, count - 1, distance_cost, make_heuristic(graph, count - 1, 1.0))

    assert len(result.path_edges) == count - 1
    assert result.cost == pytest.approx(count - 1)


def grid(size: int) -> Graph:
    graph = Graph()
    for row in range(size):
        for column in range(size):
            graph.add_vertex(Vertex(row * size + column, float(column), float(row)))

    edge_id = 0
    for row in range(size):
        for column in range(size):
            here = row * size + column
            if column + 1 < size:
                graph.add_edge(Edge(edge_id, here, here + 1, 1.0, 1.0, 1))
                edge_id += 1
            if row + 1 < size:
                graph.add_edge(Edge(edge_id, here, here + size, 1.0, 1.0, 1))
                edge_id += 1

    return graph


def test_astar_expands_fewer_vertices_on_a_grid():
    # Corner to corner every vertex lies on a shortest path, so use opposite side midpoints.
    graph = grid(12)
    source = 6 * 12
    target = 6 * 12 + 11

    plain = dijkstra(graph, source, target, distance_cost)
    guided = astar(graph, source, target, distance_cost, make_heuristic(graph, target, 1.0))

    assert guided.cost == plain.cost
    assert guided.expanded < plain.expanded


def test_counters_record_heap_and_relax_steps():
    counters = Counters()
    result = dijkstra(grid(4), 0, 15, distance_cost, counters=counters)

    assert counters.get("relax") == result.relaxed
    assert counters.get("visit") == result.expanded
    assert counters.get("heap_push") + counters.get("heap_pop") == result.heap_ops
