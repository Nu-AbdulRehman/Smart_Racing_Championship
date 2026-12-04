"""Optional pickups near a planned route, as 0/1 knapsack items for the resource planner.
Cost is the extra time in whole tenths of a second; benefit is the seconds a pickup is worth."""

import math
from dataclasses import dataclass

from srace.algorithms.knapsack import KnapsackItem
from srace.algorithms.shortest_path import dijkstra
from srace.core.graph import Edge, Graph, VertexType
from srace.core.rules import Rules

TENTHS_PER_SECOND = 10
PICKUP_TYPES = (VertexType.NITRO_PICKUP, VertexType.FUEL_STATION)

# Guards against 4.0000000001 seconds rounding up to 41 tenths.
ROUNDING_SLACK = 1e-9


@dataclass(slots=True, frozen=True)
class Pickup:
    vertex_id: int
    kind: VertexType
    extra_seconds: float
    benefit: float


def edge_time(edge: Edge) -> float:
    return edge.base_time


def route_vertices(graph: Graph, start: int, route_edges: list[int]) -> list[int]:
    """Every vertex the route passes, starting with start."""
    vertices = [start]
    here = start

    for edge_id in route_edges:
        here = graph.edges[edge_id].other(here)
        vertices.append(here)

    return vertices


def pickup_benefit(kind: VertexType, rules: Rules, fuel_seconds_per_unit: float) -> float:
    """Nitro: seconds saved over one boost. Fuel: the purchase cap as a safety margin,
    converted to seconds with fuel_seconds_per_unit."""
    if kind == VertexType.NITRO_PICKUP:
        return rules.nitro.duration * (1 - 1 / rules.nitro.speed_multiplier)

    return rules.fuel.max_purchase * fuel_seconds_per_unit


def detour_seconds(graph: Graph, on_route: set[int], target: int) -> float:
    """Cheapest out-and-back trip from a route vertex to target; 0 when target is on it.
    One search back from target, then one search out from each route vertex."""
    if target in on_route:
        return 0.0

    back = dijkstra(graph, target, None, edge_time).distances
    best = math.inf

    for vertex_id in on_route:
        if vertex_id not in back:
            continue

        out = dijkstra(graph, vertex_id, target, edge_time)
        if out.is_found:
            best = min(best, out.cost + back[vertex_id])

    return best


def find_pickups(
    graph: Graph,
    start: int,
    route_edges: list[int],
    rules: Rules,
    fuel_seconds_per_unit: float,
) -> list[Pickup]:
    """Active pickups a racer on this route can reach, in vertex id order."""
    on_route = set(route_vertices(graph, start, route_edges))
    pickups = []

    for vertex_id in sorted(graph.vertices):
        vertex = graph.vertices[vertex_id]
        if vertex.type not in PICKUP_TYPES or not vertex.active:
            continue

        extra = detour_seconds(graph, on_route, vertex_id)
        if extra == math.inf:
            continue

        # A fuel stop also costs the time spent standing at the pump.
        if vertex.type == VertexType.FUEL_STATION:
            extra += rules.fuel.stop_time

        benefit = pickup_benefit(vertex.type, rules, fuel_seconds_per_unit)
        pickups.append(Pickup(vertex_id, vertex.type, extra, benefit))

    return pickups


def knapsack_items(pickups: list[Pickup]) -> list[KnapsackItem]:
    items = []

    for pickup in pickups:
        cost = math.ceil(pickup.extra_seconds * TENTHS_PER_SECOND - ROUNDING_SLACK)
        items.append(KnapsackItem(pickup.vertex_id, cost, pickup.benefit))

    return items
