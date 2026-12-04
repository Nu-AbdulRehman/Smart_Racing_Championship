"""Procedural circuits: points -> candidates -> Prim MST -> extra roads and shortcuts ->
one-way roads -> backtracking placement -> validator, retried with the same rng until valid."""

import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

from srace.algorithms.backtracking import Placement, PlacementConstraints, place
from srace.algorithms.mst import prim
from srace.algorithms.track_layout import (
    add_extra_roads,
    add_shortcuts,
    candidate_roads,
    degree,
    scatter_points,
)
from srace.algorithms.track_validator import ValidationReport, ValidatorLimits, validate_track
from srace.algorithms.traversal import bridges
from srace.core.cost import CostTerms, PresetBook, reference_values
from srace.core.graph import Edge, Graph, Vertex, VertexType
from srace.core.instrumentation import Counters, Tracer
from srace.core.rules import FuelRules
from srace.core.track_io import Track

DEFAULT_GENERATOR_PATH = Path(__file__).resolve().parents[3] / "config" / "generator.json"


@dataclass(slots=True)
class GeneratorInputs:
    """Everything a generation run reads: generator.json, validator limits, rules, laps.
    With presets set, the validator also checks fuel along every preset's race route."""

    settings: dict
    limits: ValidatorLimits
    fuel: FuelRules
    cost_terms: CostTerms
    laps: int
    name: str = "Generated"
    presets: PresetBook | None = None


@dataclass(slots=True)
class Attempt:
    number: int
    report: ValidationReport
    track: Track | None


@dataclass(slots=True)
class GenerationResult:
    track: Track | None
    attempts: list[Attempt] = field(default_factory=list)

    def rejected(self) -> list[Attempt]:
        failures = []

        for attempt in self.attempts:
            if not attempt.report.ok:
                failures.append(attempt)

        return failures


def load_generator_settings(path: Path = DEFAULT_GENERATOR_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def generate_track(
    seed: int,
    inputs: GeneratorInputs,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> GenerationResult:
    """First valid candidate within the retry limit, plus every rejected attempt's reasons.
    Each attempt is O(V^2 + E log E) for layout plus placement and validation."""
    rng = random.Random(seed)
    result = GenerationResult(None)

    for number in range(1, inputs.settings["retries"] + 1):
        track = build_candidate(rng, seed, inputs, counters, tracer)
        report = check_candidate(track, inputs)
        result.attempts.append(Attempt(number, report, track))

        if report.ok:
            result.track = track
            return result

    return result


def check_candidate(track: Track | None, inputs: GeneratorInputs) -> ValidationReport:
    if track is None:
        report = ValidationReport()
        report.fail("backtracking found no placement within its step budget")
        return report

    return validate_track(track, inputs.limits, inputs.fuel, presets=inputs.presets)


def build_candidate(
    rng: random.Random,
    seed: int,
    inputs: GeneratorInputs,
    counters: Counters | None,
    tracer: Tracer | None,
) -> Track | None:
    settings = inputs.settings
    sketch = scatter_points(rng, settings["area"], settings["points"])
    roads = candidate_roads(sketch, settings["candidates"]["k_nearest"])

    backbone = prim(list(sketch.vertices), roads, counters, tracer)
    layout = backbone_graph(sketch, backbone)
    reserved = reserve_dead_ends(layout, rng, settings["placement"]["reserved_dead_ends"])

    add_extra_roads(layout, spare_roads(roads, backbone), rng, settings["extras"], reserved)
    max_degree = settings["extras"]["max_degree"]
    shortcuts = add_shortcuts(layout, rng, settings["shortcuts"], max_degree, reserved)

    graph = finished_graph(layout, shortcuts, rng, settings)
    start = pick_start(graph, rng, reserved)
    constraints = placement_constraints(graph, start, settings["placement"], reserved, shortcuts)

    placement = place(graph, constraints, rng, counters, tracer)
    if placement is None:
        return None

    decorate(graph, placement, reserved, rng, settings["roads"])

    return make_track(graph, placement, seed, inputs)


def backbone_graph(sketch: Graph, backbone: list[Edge]) -> Graph:
    layout = Graph()

    for vertex in sketch.vertices.values():
        layout.add_vertex(Vertex(vertex.id, vertex.x, vertex.y))

    for road in backbone:
        layout.add_edge(Edge(layout.edge_count(), road.u, road.v, road.distance, road.distance, 0))

    return layout


def spare_roads(roads: list[Edge], backbone: list[Edge]) -> list[Edge]:
    used = set()
    for road in backbone:
        used.add(road.id)

    spare = []
    for road in roads:
        if road.id not in used:
            spare.append(road)

    return spare


def reserve_dead_ends(layout: Graph, rng: random.Random, count: int) -> list[int]:
    """Keeps a few tree leaves as leaves, so the circuit always has dead ends."""
    leaves = []

    for vertex_id in layout.vertices:
        if degree(layout, vertex_id) == 1:
            leaves.append(vertex_id)

    rng.shuffle(leaves)

    return leaves[:count]


def finished_graph(
    layout: Graph, shortcuts: list[int], rng: random.Random, settings: dict
) -> Graph:
    """Copies the layout with real road attributes; some non-bridge roads become one-way."""
    graph = Graph()
    for vertex in layout.vertices.values():
        graph.add_vertex(Vertex(vertex.id, vertex.x, vertex.y))

    bridge_ids = bridges(layout)
    for road in layout.edges.values():
        is_shortcut = road.id in shortcuts
        can_be_one_way = not is_shortcut and road.id not in bridge_ids
        is_one_way = can_be_one_way and rng.random() < settings["one_way"]["fraction"]

        edge = finished_road(road, is_shortcut, is_one_way, rng, settings)
        graph.add_edge(edge)

    return graph


def finished_road(
    road: Edge, is_shortcut: bool, is_one_way: bool, rng: random.Random, settings: dict
) -> Edge:
    roads = settings["roads"]
    u, v = road.u, road.v
    if is_one_way and rng.choice((True, False)):
        u, v = v, u

    difficulty = weighted_difficulty(rng, roads["difficulty_weights"])
    if is_shortcut:
        difficulty = max(difficulty, settings["shortcuts"]["difficulty"])

    stretch = rng.uniform(roads["length_factor_min"], roads["length_factor_max"])
    # Round up so a road is never shorter than its straight line (A* stays admissible).
    distance = math.ceil(road.distance * stretch * 10) / 10
    base_time = round(distance / roads["speed_by_difficulty"][difficulty - 1], 2)
    fuel = max(1, round(distance * roads["fuel_per_distance"]))

    return Edge(
        road.id,
        u,
        v,
        distance,
        base_time,
        fuel,
        difficulty,
        is_shortcut=is_shortcut,
        directed=is_one_way,
    )


def weighted_difficulty(rng: random.Random, weights: list[int]) -> int:
    """Difficulty 1 to len(weights), drawn with the given relative weights."""
    roll = rng.randrange(sum(weights))

    for index, weight in enumerate(weights):
        if roll < weight:
            return index + 1
        roll -= weight

    return len(weights)


def pick_start(graph: Graph, rng: random.Random, reserved: list[int]) -> int:
    options = []

    for vertex_id in graph.vertices:
        if vertex_id not in reserved and degree(graph, vertex_id) >= 2:
            options.append(vertex_id)

    return rng.choice(options)


def placement_constraints(
    graph: Graph, start: int, settings: dict, reserved: list[int], shortcuts: list[int]
) -> PlacementConstraints:
    return PlacementConstraints(
        start_vertex=start,
        checkpoint_count=settings["checkpoint_count"],
        checkpoint_min_gap=settings["checkpoint_min_gap"],
        checkpoint_max_gap=settings["checkpoint_max_gap"],
        max_fuel_gap_legs=settings["max_fuel_gap_legs"],
        nitro_count=settings["nitro_count"],
        obstacle_count=settings["obstacle_count"],
        max_steps=settings["max_steps"],
        reserved_vertices=list(reserved),
        forbidden_obstacle_edges=bridges(graph) + shortcuts,
    )


def decorate(
    graph: Graph, placement: Placement, reserved: list[int], rng: random.Random, roads: dict
) -> None:
    """Writes the placement into vertex types and obstacle penalties."""
    graph.vertices[placement.route_vertices[0]].type = VertexType.START

    for order, vertex_id in enumerate(placement.checkpoints, start=1):
        graph.vertices[vertex_id].type = VertexType.CHECKPOINT
        graph.vertices[vertex_id].checkpoint_order = order

    for vertex_id in placement.fuel_stations:
        graph.vertices[vertex_id].type = VertexType.FUEL_STATION
    for vertex_id in placement.nitro_pickups:
        graph.vertices[vertex_id].type = VertexType.NITRO_PICKUP
    for vertex_id in reserved:
        graph.vertices[vertex_id].type = VertexType.DEAD_END

    for edge_id in placement.obstacles:
        penalty = rng.uniform(roads["obstacle_penalty_min"], roads["obstacle_penalty_max"])
        graph.edges[edge_id].obstacle_penalty = round(penalty, 2)


def make_track(graph: Graph, placement: Placement, seed: int, inputs: GeneratorInputs) -> Track:
    reference = reference_values(graph, inputs.cost_terms)
    start = placement.route_vertices[0]

    return Track(
        name=inputs.name,
        seed=seed,
        graph=graph,
        laps=inputs.laps,
        start_vertex=start,
        lap_boundary_vertex=start,
        checkpoint_sequence=list(placement.checkpoints),
        opponent_routes={"main": list(placement.route_edges), "detours": {}},
        reference={"distance": reference.distance, "time": reference.time, "fuel": reference.fuel},
    )
