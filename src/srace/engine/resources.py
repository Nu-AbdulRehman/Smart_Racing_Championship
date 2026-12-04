"""Fuel use, refuel recommendations from the refuelling DP, and nitro charges.
Every fuel figure comes from edge_fuel, so the planner and the race always agree."""

import math

from srace.algorithms.refuel import RefuelPlan, RouteStop, plan_refuel
from srace.algorithms.shortest_path import dijkstra
from srace.core.graph import Edge, EffectiveEdge, Graph, VertexType
from srace.core.models import Racer
from srace.core.rules import Rules

# Guards against a cost like 3.0000000001 rounding up to 4.
ROUNDING_SLACK = 1e-9


def edge_fuel(edge: Edge, state: EffectiveEdge, rules: Rules, is_nitro: bool) -> int:
    """Whole fuel units to drive an edge: fuelCost x (1 + 0.1 x (difficulty - 1)), x2 on nitro.
    Rounded up, so a plan never runs a tank dry by a fraction."""
    amount = edge.fuel_cost * (1.0 + rules.fuel.difficulty_factor * (state.difficulty - 1))

    if is_nitro:
        amount *= rules.fuel.nitro_multiplier

    return math.ceil(amount - ROUNDING_SLACK)


def is_fuel_low(racer: Racer, rules: Rules) -> bool:
    return racer.fuel < rules.fuel.ai_refuel_threshold * rules.fuel.max_fuel


def is_open_station(graph: Graph, vertex_id: int) -> bool:
    vertex = graph.vertices[vertex_id]
    return vertex.type == VertexType.FUEL_STATION and vertex.active


def has_station_in_reach(graph: Graph, vertex_id: int, fuel: int, rules: Rules) -> bool:
    """True when another open station can be reached over open roads on the fuel left."""

    def fuel_cost(edge: Edge) -> float:
        return edge_fuel(edge, graph.effective(edge), rules, False)

    used_to_reach = dijkstra(graph, vertex_id, None, fuel_cost).distances

    for station_id, used in used_to_reach.items():
        if station_id != vertex_id and used <= fuel and is_open_station(graph, station_id):
            return True

    return False


def route_fuel(graph: Graph, route_edges: list[int], rules: Rules) -> int:
    total = 0

    for edge_id in route_edges:
        edge = graph.edges[edge_id]
        total += edge_fuel(edge, graph.effective(edge), rules, False)

    return total


def route_stops(
    graph: Graph, start_vertex: int, route_edges: list[int], rules: Rules
) -> tuple[list[RouteStop], list[int]]:
    """Each vertex along the route is a stop, numbered by its place on the route,
    because a circuit passes the same station once per lap."""
    stops = [RouteStop(0, is_open_station(graph, start_vertex))]
    legs = []
    here = start_vertex

    for place, edge_id in enumerate(route_edges, start=1):
        edge = graph.edges[edge_id]
        legs.append(edge_fuel(edge, graph.effective(edge), rules, False))

        here = edge.other(here)
        stops.append(RouteStop(place, is_open_station(graph, here)))

    return stops, legs


def recommend_refuel(
    graph: Graph, racer: Racer, route_edges: list[int], rules: Rules
) -> RefuelPlan:
    """The least-stop-time refuel plan for the rest of the racer's route."""
    stops, legs = route_stops(graph, racer.current_vertex, route_edges, rules)
    fuel = rules.fuel

    return plan_refuel(
        stops, legs, fuel.max_fuel, racer.fuel, fuel.stop_time, max_purchase=fuel.max_purchase
    )


def purchase_here(plan: RefuelPlan) -> int:
    """How much the plan buys at the racer's current vertex (stop 0)."""
    for stop_id, amount in plan.purchases:
        if stop_id == 0:
            return amount

    return 0


def fill_amount(racer: Racer, rules: Rules) -> int:
    """The most one stop can buy: up to a full tank, at most the purchase cap."""
    space_left = rules.fuel.max_fuel - racer.fuel
    return max(0, min(space_left, rules.fuel.max_purchase))


def needs_fuel_for_route(graph: Graph, racer: Racer, route_edges: list[int], rules: Rules) -> bool:
    return route_fuel(graph, route_edges, rules) > racer.fuel


def can_use_nitro(racer: Racer, now: float) -> bool:
    return racer.nitro_charges > 0 and racer.nitro_active_until <= now


def start_nitro(racer: Racer, now: float, rules: Rules) -> None:
    racer.nitro_charges -= 1
    racer.nitro_active_until = now + rules.nitro.duration


def add_nitro_charge(racer: Racer, rules: Rules) -> bool:
    """Returns False when the racer already holds the most charges allowed."""
    if racer.nitro_charges >= rules.nitro.max_charges:
        return False

    racer.nitro_charges += 1

    return True
