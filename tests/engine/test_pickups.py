import math

import pytest

from srace.core.graph import Edge, Graph, Vertex, VertexType
from srace.core.rules import load_rules
from srace.engine.pickups import (
    find_pickups,
    knapsack_items,
    pickup_benefit,
    route_vertices,
)

RULES = load_rules()
FUEL_SECONDS = 0.05


def line_graph() -> Graph:
    """0 - 1 - 2 is the route; 3 hangs off 1 (2 s each way); 4 is cut off; 5 is inactive."""
    graph = Graph()
    vertex_types = [
        VertexType.START,
        VertexType.INTERSECTION,
        VertexType.CHECKPOINT,
        VertexType.NITRO_PICKUP,
        VertexType.FUEL_STATION,
        VertexType.NITRO_PICKUP,
    ]
    for vertex_id, vertex_type in enumerate(vertex_types):
        graph.add_vertex(Vertex(vertex_id, float(vertex_id * 10), 0.0, vertex_type))

    graph.vertices[5].active = False
    roads = [(0, 0, 1, 5.0), (1, 1, 2, 5.0), (2, 1, 3, 2.0), (3, 2, 5, 1.0)]
    for edge_id, u, v, seconds in roads:
        graph.add_edge(Edge(edge_id, u, v, 100.0, seconds, 1))

    return graph


def test_route_vertices_follow_the_edges_from_the_start():
    assert route_vertices(line_graph(), 0, [0, 1]) == [0, 1, 2]


def test_off_route_pickup_costs_the_out_and_back_detour():
    pickups = find_pickups(line_graph(), 0, [0, 1], RULES, FUEL_SECONDS)

    assert [pickup.vertex_id for pickup in pickups] == [3]
    assert pickups[0].extra_seconds == pytest.approx(4.0)


def test_unreachable_and_inactive_pickups_are_not_offered():
    vertex_ids = []
    for pickup in find_pickups(line_graph(), 0, [0, 1], RULES, FUEL_SECONDS):
        vertex_ids.append(pickup.vertex_id)

    assert 4 not in vertex_ids
    assert 5 not in vertex_ids


def test_fuel_station_on_the_route_costs_only_the_stop_time():
    graph = line_graph()
    graph.vertices[2].type = VertexType.FUEL_STATION

    pickups = find_pickups(graph, 0, [0, 1], RULES, FUEL_SECONDS)
    station = pickups[0]

    assert station.vertex_id == 2
    assert station.kind == VertexType.FUEL_STATION
    assert station.extra_seconds == pytest.approx(RULES.fuel.stop_time)


def test_benefits_come_from_the_rules():
    nitro = RULES.nitro.duration * (1 - 1 / RULES.nitro.speed_multiplier)
    fuel = RULES.fuel.max_purchase * FUEL_SECONDS

    assert pickup_benefit(VertexType.NITRO_PICKUP, RULES, FUEL_SECONDS) == pytest.approx(nitro)
    assert pickup_benefit(VertexType.FUEL_STATION, RULES, FUEL_SECONDS) == pytest.approx(fuel)


def test_items_cost_whole_tenths_rounded_up_and_keep_vertex_ids():
    pickups = find_pickups(line_graph(), 0, [0, 1], RULES, FUEL_SECONDS)
    items = knapsack_items(pickups)

    assert items[0].item_id == 3
    assert items[0].cost == 40
    assert items[0].benefit == pytest.approx(pickups[0].benefit)
    assert math.isclose(items[0].cost / 10, pickups[0].extra_seconds)
