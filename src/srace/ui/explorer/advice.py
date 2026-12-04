"""Resource recommendation for a planned race: the refuelling DP plus DP and greedy pickups.
Uses the engine's own fuel rules, so the advice holds when a racer follows it."""

from dataclasses import dataclass, field

from srace.algorithms.knapsack import KnapsackItem, dp_knapsack, greedy_knapsack
from srace.algorithms.refuel import RefuelPlan
from srace.core.models import Racer
from srace.core.rules import Rules
from srace.core.track_io import Track
from srace.engine.pickups import Pickup, find_pickups, knapsack_items, route_vertices
from srace.engine.resources import recommend_refuel


@dataclass(slots=True)
class ResourceAdvice:
    """refuel_stops lists (vertex id, fuel bought) in route order."""

    refuel: RefuelPlan
    refuel_stops: list[tuple[int, int]]
    pickups: list[Pickup]
    items: list[KnapsackItem]
    budget: int
    optimal_value: float
    optimal_ids: list[int] = field(default_factory=list)
    quick_value: float = 0.0
    quick_ids: list[int] = field(default_factory=list)


def starting_racer(track: Track, rules: Rules) -> Racer:
    return Racer(
        0, "player", is_player=True, current_vertex=track.start_vertex, fuel=rules.fuel.start_fuel
    )


def refuel_stops(track: Track, route_edges: list[int], plan: RefuelPlan) -> list[tuple[int, int]]:
    """Stop ids count places along the route, so map each one back to its vertex."""
    vertices = route_vertices(track.graph, track.start_vertex, route_edges)
    stops = []

    for place, amount in plan.purchases:
        stops.append((vertices[place], amount))

    return stops


def advise(
    track: Track,
    route_edges: list[int],
    rules: Rules,
    budget: int,
    fuel_seconds_per_unit: float,
) -> ResourceAdvice:
    graph = track.graph
    refuel = recommend_refuel(graph, starting_racer(track, rules), route_edges, rules)
    stops = refuel_stops(track, route_edges, refuel)

    pickups = find_pickups(graph, track.start_vertex, route_edges, rules, fuel_seconds_per_unit)
    items = knapsack_items(pickups)

    optimal_value, optimal_ids, _table = dp_knapsack(items, budget)
    quick_value, quick_ids = greedy_knapsack(items, budget)

    return ResourceAdvice(
        refuel, stops, pickups, items, budget, optimal_value, optimal_ids, quick_value, quick_ids
    )
