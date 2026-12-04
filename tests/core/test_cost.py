import math
import random
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from srace.core.cost import (
    CostWeights,
    Reference,
    astar_ratio,
    load_presets,
    percentile,
    reference_values,
    straight_line,
)
from srace.core.graph import (
    RESTRICTED_SPEED_CAP,
    Edge,
    EdgeStatus,
    EffectiveEdge,
    Graph,
    Vertex,
)
from srace.core.track_io import load_track
from tests.algorithms.graph_helpers import random_graph

TINY_TRACK = Path(__file__).resolve().parents[1] / "data" / "tiny_track.json"
FUEL_FACTOR = 0.1
BOOK = load_presets()


def one_edge_graph(difficulty: int = 1, obstacle: float = 0.0) -> Graph:
    graph = Graph()
    graph.add_vertex(Vertex(0, 0.0, 0.0))
    graph.add_vertex(Vertex(1, 30.0, 40.0))

    edge = Edge(0, 0, 1, 100.0, 10.0, 8, difficulty=difficulty, obstacle_penalty=obstacle)
    graph.add_edge(edge)

    return graph


def model(name: str = "balanced", reference: Reference | None = None):
    if reference is None:
        reference = Reference(100.0, 10.0, 8.0)

    return BOOK.model(name, reference, FUEL_FACTOR)


def test_four_presets_load_and_each_sums_to_one():
    assert list(BOOK.presets) == ["balanced", "speed", "economy", "safety"]

    for weights in BOOK.presets.values():
        total = weights.distance + weights.time + weights.fuel + weights.risk + weights.obstacle
        assert total == pytest.approx(1.0)


def test_plain_edge_cost_by_hand():
    graph = one_edge_graph(difficulty=3, obstacle=0.2)
    parts = model().breakdown(graph, graph.edges[0])

    # distance 1.0, time 1.0, fuel 8*1.2/8 = 1.2, risk 2/4, obstacle 0.2.
    assert parts.distance == pytest.approx(0.20)
    assert parts.time == pytest.approx(0.25)
    assert parts.fuel == pytest.approx(0.20 * 1.2)
    assert parts.risk == pytest.approx(0.20 * 0.5)
    assert parts.obstacle == pytest.approx(0.15 * 0.2)


def test_oil_and_speed_cap_raise_the_cost():
    graph = one_edge_graph()
    edge = graph.edges[0]
    calm = model().breakdown(graph, edge)

    graph.resolver = lambda edge: EffectiveEdge(False, 3.0, 5.0, True, 0.8)
    stormy = model().breakdown(graph, edge)

    assert stormy.time == pytest.approx(0.25 * 2.0)
    assert stormy.obstacle == pytest.approx(0.15 * 1.0)
    assert stormy.total > calm.total


def test_road_loaded_as_restricted_is_slower_and_costs_more():
    graph = Graph()
    graph.add_vertex(Vertex(0, 0.0, 0.0))
    graph.add_vertex(Vertex(1, 300.0, 0.0))

    graph.add_edge(Edge(0, 0, 1, 300.0, 10.0, 8))
    graph.add_edge(Edge(1, 0, 1, 300.0, 10.0, 8, status=EdgeStatus.RESTRICTED))
    open_road = model().breakdown(graph, graph.edges[0])
    restricted = model().breakdown(graph, graph.edges[1])

    state = graph.resolver(graph.edges[1])
    assert state.speed_cap == RESTRICTED_SPEED_CAP
    assert model().effective_time(graph.edges[1], state) == pytest.approx(300.0 / state.speed_cap)

    assert restricted.time > open_road.time
    assert restricted.total > open_road.total


def test_zero_reference_turns_the_term_off():
    graph = one_edge_graph()
    parts = model(reference=Reference(0.0, 10.0, 8.0)).breakdown(graph, graph.edges[0])

    assert parts.distance == 0.0


def test_custom_weights_feed_the_same_formula():
    graph = one_edge_graph()
    custom = BOOK.custom(CostWeights(0, 1, 0, 0, 0), Reference(100.0, 10.0, 8.0), FUEL_FACTOR)

    assert custom.breakdown(graph, graph.edges[0]).total == pytest.approx(1.0)


def test_percentile_is_nearest_rank():
    assert percentile([], 95) == 0.0
    assert percentile([5.0], 95) == 5.0
    assert percentile(list(range(1, 101)), 95) == 95
    assert percentile([3.0, 1.0, 2.0], 50) == 2.0


def test_tiny_track_reference_values():
    track = load_track(TINY_TRACK)
    reference = reference_values(track.graph, BOOK.terms)

    assert reference.distance == 141.5
    assert reference.fuel == 4.0


@settings(max_examples=100, deadline=None)
@given(st.integers(0, 10_000), st.integers(2, 12), st.integers(1, 25), st.booleans())
def test_terms_sum_and_k_is_a_lower_bound(seed, vertex_count, edge_count, directed):
    rng = random.Random(seed)
    graph = random_graph(rng, vertex_count, edge_count, directed)
    reference = reference_values(graph, BOOK.terms)

    for name in BOOK.presets:
        cost_model = BOOK.model(name, reference, FUEL_FACTOR)
        k = astar_ratio(graph, cost_model)

        for edge in graph.edges.values():
            parts = cost_model.breakdown(graph, edge)
            five = parts.distance + parts.time + parts.fuel + parts.risk + parts.obstacle

            assert five == pytest.approx(parts.total)
            assert k * straight_line(graph, edge) <= parts.total + 1e-9


def test_k_is_zero_without_any_edge_length():
    graph = Graph()
    graph.add_vertex(Vertex(0, 0.0, 0.0))

    assert astar_ratio(graph, model()) == 0.0
    assert math.isfinite(astar_ratio(one_edge_graph(), model()))
