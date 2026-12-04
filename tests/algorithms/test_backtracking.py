import random

from srace.algorithms.backtracking import (
    RULE_FUEL_GAP,
    Placement,
    PlacementConstraints,
    SearchBudget,
    first_uncovered_window,
    place,
    place_stations,
    served_legs,
)
from srace.algorithms.traversal import bfs, bridges
from srace.core.graph import Edge, Graph, Vertex
from srace.core.instrumentation import Tracer


def ring_with_spur(size: int) -> Graph:
    """A ring 0..size-1 with chords every third vertex and one spur vertex at the end."""
    graph = Graph()
    for vertex_id in range(size + 1):
        graph.add_vertex(Vertex(vertex_id, float(vertex_id), 0.0))

    for vertex_id in range(size):
        graph.add_edge(Edge(graph.edge_count(), vertex_id, (vertex_id + 1) % size, size, 1.0, 1))
    for vertex_id in range(0, size - 3, 3):
        graph.add_edge(Edge(graph.edge_count(), vertex_id, vertex_id + 3, size, 1.0, 1))

    graph.add_edge(Edge(graph.edge_count(), 0, size, size, 1.0, 1))

    return graph


def constraints(**changes) -> PlacementConstraints:
    values = {
        "start_vertex": 0,
        "checkpoint_count": 5,
        "checkpoint_min_gap": 2,
        "checkpoint_max_gap": 3,
        "max_fuel_gap_legs": 3,
        "nitro_count": 1,
        "obstacle_count": 2,
        "max_steps": 5000,
        "reserved_vertices": [24],
    }
    values.update(changes)

    return PlacementConstraints(**values)


def test_placement_meets_every_rule():
    graph = ring_with_spur(24)
    rules = constraints(forbidden_obstacle_edges=bridges(graph))
    placement = place(graph, rules, random.Random(3))

    assert placement is not None
    assert len(set(placement.checkpoints)) == 5
    assert 0 not in placement.checkpoints and 24 not in placement.checkpoints

    here = 0
    for checkpoint in placement.checkpoints:
        assert 2 <= bfs(graph, here).dist_edges[checkpoint] <= 3
        here = checkpoint

    served = [False] * 6
    for index, vertex_id in enumerate(placement.route_vertices):
        if vertex_id in placement.fuel_stations:
            served[placement.route_legs[index]] = True
    assert first_uncovered_window(served, 3) is None

    first, second = (graph.edges[edge_id] for edge_id in placement.obstacles)
    assert not {first.u, first.v} & {second.u, second.v}
    assert not set(placement.obstacles) & set(bridges(graph))


def test_same_seed_gives_same_placement():
    graph = ring_with_spur(24)
    first = place(graph, constraints(), random.Random(9))
    second = place(graph, constraints(), random.Random(9))

    assert first == second


def test_impossible_request_returns_none():
    graph = ring_with_spur(24)

    assert place(graph, constraints(checkpoint_count=30), random.Random(1)) is None
    assert place(graph, constraints(obstacle_count=40), random.Random(1)) is None


def test_step_budget_stops_the_search():
    graph = ring_with_spur(24)

    assert place(graph, constraints(max_steps=3), random.Random(1)) is None


def hand_lap() -> Placement:
    # Lap 0 -> 1 -> 2(cp) -> 3 -> 4(cp) -> 5 -> 0, so legs are 0, 1 and 2.
    return Placement([2, 4], [0, 1, 2, 3, 4, 5, 0], [0, 0, 0, 1, 1, 2, 2])


def test_station_search_covers_every_window():
    budget = SearchBudget(100, random.Random(2))
    stations = place_stations(hand_lap(), constraints(max_fuel_gap_legs=2), budget, [])

    assert stations is not None
    served = served_legs(3, {1: [0], 3: [1], 5: [2]}, stations)
    assert first_uncovered_window(served, 2) is None


def test_fuel_rule_rejection_is_traced_by_name():
    tracer = Tracer()
    budget = SearchBudget(100, random.Random(2), tracer=tracer)
    rules = constraints(max_fuel_gap_legs=2, reserved_vertices=[1, 3, 5])

    assert place_stations(hand_lap(), rules, budget, []) is None
    assert tracer.steps[-1].payload["rule"] == RULE_FUEL_GAP


def test_uncovered_window_wraps_into_the_next_lap():
    assert first_uncovered_window([True, False, False, True], 3) is None
    assert first_uncovered_window([True, False, False, False], 3) == 1
    assert first_uncovered_window([False, False, False, True, False], 2) == 0
