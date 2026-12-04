"""Inputs for the Algorithm Lab: the chosen circuit plus seeded data for the data algorithms.
Built once per circuit and seed, so stepping back and forth always replays the same run."""

import random
from dataclasses import dataclass
from typing import Any

from srace.algorithms.knapsack import KnapsackItem
from srace.algorithms.refuel import RouteStop
from srace.algorithms.shortest_path import dijkstra, make_heuristic
from srace.core.cost import CostModel, astar_ratio, load_presets, reference_from_dict
from srace.core.graph import Edge, VertexType
from srace.core.models import ChampionshipEntry
from srace.core.rules import Rules
from srace.core.track_io import Track


@dataclass(slots=True)
class LabInputs:
    track: Track
    seed: int
    model: CostModel
    source: int
    target: int
    heuristic_ratio: float
    lap_edges: list[int]
    stops: list[RouteStop]
    leg_fuel: list[int]
    start_fuel: int
    items: list[KnapsackItem]
    budget: int
    records: list[ChampionshipEntry]
    heap_values: list[int]
    top_k: int
    rules: Rules


def distance_cost(edge: Edge) -> float:
    return edge.distance


def lap_route(track: Track, start: int | None = None, stops: list[int] | None = None) -> list[int]:
    """Shortest-distance legs through `stops` in order; by default one lap from the start.
    Used for the refuel DP."""
    if start is None:
        start = track.start_vertex

    if stops is None:
        stops = list(track.checkpoint_sequence) + [track.lap_boundary_vertex]

    edges = []
    previous = start
    for stop in stops:
        leg = dijkstra(track.graph, previous, stop, distance_cost)
        edges.extend(leg.path_edges)
        previous = stop

    return edges


def refuel_route(
    track: Track, lap_edges: list[int], start: int | None = None
) -> tuple[list[RouteStop], list[int]]:
    graph = track.graph
    vertex = track.start_vertex if start is None else start
    stops = [RouteStop(vertex, False)]
    leg_fuel = []

    for edge_id in lap_edges:
        edge = graph.edges[edge_id]
        vertex = edge.other(vertex)
        is_station = graph.vertices[vertex].type == VertexType.FUEL_STATION

        stops.append(RouteStop(vertex, is_station))
        leg_fuel.append(edge.fuel_cost)

    return stops, leg_fuel


def seeded_items(rng: random.Random, lab: dict[str, Any]) -> list[KnapsackItem]:
    items = []
    for item_id in range(lab["knapsack_items"]):
        cost = rng.randint(1, lab["knapsack_max_cost"])
        items.append(KnapsackItem(item_id, cost, rng.randint(1, lab["knapsack_max_benefit"])))

    return items


def seeded_records(rng: random.Random, lab: dict[str, Any]) -> list[ChampionshipEntry]:
    # A small points range on purpose, so ties exercise the full comparator.
    records = []
    for racer_id in range(lab["records"]):
        points = rng.randint(0, lab["record_max_points"]) // 5 * 5
        wins = rng.randint(0, 2)
        entry = ChampionshipEntry(racer_id, f"Racer {racer_id}", points, wins, rng.randint(3, 30))
        records.append(entry)

    return records


def build_inputs(track: Track, seed: int, rules: Rules, lab: dict[str, Any]) -> LabInputs:
    rng = random.Random(seed)
    book = load_presets()
    model = book.model(
        lab["preset"], reference_from_dict(track.reference), rules.fuel.difficulty_factor
    )

    sequence = track.checkpoint_sequence
    target = sequence[len(sequence) // 2]

    lap_edges = lap_route(track)
    stops, leg_fuel = refuel_route(track, lap_edges)
    start_fuel = round(rules.fuel.max_fuel * lab["refuel_start_fraction"])

    values = []
    for _ in range(lab["heap_values"]):
        values.append(rng.randint(1, 99))

    return LabInputs(
        track=track,
        seed=seed,
        model=model,
        source=track.start_vertex,
        target=target,
        heuristic_ratio=astar_ratio(track.graph, model),
        lap_edges=lap_edges,
        stops=stops,
        leg_fuel=leg_fuel,
        start_fuel=start_fuel,
        items=seeded_items(rng, lab),
        budget=lab["knapsack_budget"],
        records=seeded_records(rng, lab),
        heap_values=values,
        top_k=lab["top_k"],
        rules=rules,
    )


def make_astar_heuristic(inputs: LabInputs):
    return make_heuristic(inputs.track.graph, inputs.target, inputs.heuristic_ratio)
