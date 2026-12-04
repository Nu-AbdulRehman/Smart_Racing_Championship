"""Playability checks for hand-made and generated circuits, each failure with a reason.
Every check runs, so the Track Explorer can list all the problems with a rejected candidate."""

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

from srace.algorithms.refuel import RefuelPlan, RouteStop, plan_refuel
from srace.algorithms.routing import RouteRequest, plan_route
from srace.algorithms.shortest_path import CostFn, dijkstra
from srace.algorithms.traversal import (
    bfs,
    bounded_simple_paths,
    dead_ends,
    find_cycle,
    undirected_exits,
)
from srace.core.cost import CostModel, PresetBook, reference_from_dict, reference_values
from srace.core.graph import Edge, Graph, VertexType
from srace.core.rules import FuelRules
from srace.core.track_io import Track

DEFAULT_GENERATOR_PATH = Path(__file__).resolve().parents[3] / "config" / "generator.json"
FLOAT_GUARD = 6


@dataclass(slots=True, frozen=True)
class ValidatorLimits:
    min_checkpoints: int
    min_shortcuts: int
    min_alternative_routes: int
    min_cycles: int
    min_dead_ends: int
    min_intersections: int
    min_fuel_stations: int
    min_nitro_pickups: int
    min_obstacles: int
    min_difficulty_levels: int
    min_laps: int
    alternative_search_paths: int
    alternative_search_length: int
    alternative_search_steps: int
    max_race_seconds: float


@dataclass(slots=True)
class ValidationReport:
    ok: bool = True
    reasons: list[str] = field(default_factory=list)

    def fail(self, reason: str) -> None:
        self.ok = False
        self.reasons.append(reason)


def load_limits(path: Path = DEFAULT_GENERATOR_PATH) -> ValidatorLimits:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))

    return ValidatorLimits(**raw["validator"])


def validate_track(
    track: Track, limits: ValidatorLimits, fuel: FuelRules, presets: PresetBook | None = None
) -> ValidationReport:
    """Runs every playability check; with presets, each preset's race route must refuel too.
    Time O((P+1) * L * (V+E) log V) for P presets and L legs, plus the path search and DP."""
    report = ValidationReport()

    check_counts(track, limits, report)
    check_structure(track, limits, report)

    legs = lap_legs(track)
    if check_leg_reachability(track.graph, legs, report):
        check_alternatives(track.graph, legs, limits, report)
        check_refuel(track, fuel, report)
        check_race_time(track, fuel, limits, report)

        if presets is not None:
            check_preset_refuel(track, fuel, presets, report)

    return report


def lap_legs(track: Track) -> list[tuple[int, int]]:
    """First lap from the start, then the lap return from the boundary to checkpoint 1."""
    stops = [track.start_vertex] + track.checkpoint_sequence + [track.lap_boundary_vertex]
    legs = []

    for index in range(len(stops) - 1):
        legs.append((stops[index], stops[index + 1]))

    if track.checkpoint_sequence:
        legs.append((track.lap_boundary_vertex, track.checkpoint_sequence[0]))

    return legs


def count_vertices(graph: Graph, vertex_type: VertexType) -> int:
    total = 0

    for vertex in graph.vertices.values():
        if vertex.type == vertex_type:
            total += 1

    return total


def edge_tallies(graph: Graph) -> tuple[int, int, int]:
    """Shortcut count, obstacle count and the number of distinct difficulty levels."""
    shortcuts = 0
    obstacles = 0
    levels: list[int] = []

    for edge in graph.edges.values():
        shortcuts += 1 if edge.is_shortcut else 0
        obstacles += 1 if edge.obstacle_penalty > 0 else 0

        if edge.difficulty not in levels:
            levels.append(edge.difficulty)

    return shortcuts, obstacles, len(levels)


def check_counts(track: Track, limits: ValidatorLimits, report: ValidationReport) -> None:
    graph = track.graph
    shortcuts, obstacles, levels = edge_tallies(graph)
    stations = count_vertices(graph, VertexType.FUEL_STATION)
    nitro = count_vertices(graph, VertexType.NITRO_PICKUP)

    minimums = [
        ("checkpoints", len(track.checkpoint_sequence), limits.min_checkpoints),
        ("shortcuts", shortcuts, limits.min_shortcuts),
        ("fuel stations", stations, limits.min_fuel_stations),
        ("nitro pickups", nitro, limits.min_nitro_pickups),
        ("obstacles", obstacles, limits.min_obstacles),
        ("difficulty levels", levels, limits.min_difficulty_levels),
        ("laps", track.laps, limits.min_laps),
        ("intersections", count_intersections(graph), limits.min_intersections),
    ]

    for name, found, needed in minimums:
        if found < needed:
            report.fail(f"only {found} {name}, need at least {needed}")


def count_intersections(graph: Graph) -> int:
    total = 0

    for vertex_id in graph.vertices:
        if len(undirected_exits(graph, vertex_id)) >= 3:
            total += 1

    return total


def check_structure(track: Track, limits: ValidatorLimits, report: ValidationReport) -> None:
    graph = track.graph

    if limits.min_cycles > 0 and find_cycle(graph) is None:
        report.fail("no cycle in the road network")

    found = len(dead_ends(graph, track.lap_boundary_vertex, track.start_vertex))
    if found < limits.min_dead_ends:
        report.fail(f"only {found} dead ends, need at least {limits.min_dead_ends}")


def check_leg_reachability(graph: Graph, legs: list, report: ValidationReport) -> bool:
    is_reachable = True

    for here, target in legs:
        if target not in bfs(graph, here, target).dist_edges:
            report.fail(f"checkpoint order broken: vertex {target} unreachable from {here}")
            is_reachable = False

    return is_reachable


def check_alternatives(
    graph: Graph, legs: list, limits: ValidatorLimits, report: ValidationReport
) -> None:
    """Route choice exists if at least one leg can be driven more than one way.
    Each leg's search stops after alternative_search_steps edges, so big graphs stay quick."""
    needed = limits.min_alternative_routes
    max_len = limits.alternative_search_length
    max_steps = limits.alternative_search_steps

    for here, target in legs:
        paths = bounded_simple_paths(graph, here, target, needed, max_len, max_steps=max_steps)
        if len(paths) >= needed:
            return

    report.fail(f"no leg has {needed} alternative routes")


def fuel_units(edge: Edge, fuel: FuelRules) -> int:
    """Whole fuel units to drive an edge at normal speed, rounded up to stay safe."""
    exact = edge.fuel_cost * (1.0 + fuel.difficulty_factor * (edge.difficulty - 1))

    return math.ceil(round(exact, FLOAT_GUARD))


def distance_cost(edge: Edge) -> float:
    return edge.distance


def time_cost(edge: Edge) -> float:
    return edge.base_time


def race_route(track: Track, cost_fn: CostFn = distance_cost) -> list[int] | None:
    """Edge ids of the cheapest route over every lap (shortest by default), or None if a leg
    fails."""
    lap = [track.lap_boundary_vertex] + track.checkpoint_sequence + [track.lap_boundary_vertex]
    stops = [track.start_vertex] + track.checkpoint_sequence + [track.lap_boundary_vertex]

    for _lap in range(track.laps - 1):
        stops.extend(lap[1:])

    route = []
    for index in range(len(stops) - 1):
        leg = dijkstra(track.graph, stops[index], stops[index + 1], cost_fn)
        if not leg.is_found:
            return None

        route.extend(leg.path_edges)

    return route


def route_refuel_plan(track: Track, route: list[int], fuel: FuelRules) -> RefuelPlan:
    stops, needs = refuel_inputs(track, route, fuel)

    return plan_refuel(
        stops, needs, fuel.max_fuel, fuel.start_fuel, fuel.stop_time, max_purchase=fuel.max_purchase
    )


def check_refuel(track: Track, fuel: FuelRules, report: ValidationReport) -> None:
    route = race_route(track)
    if route is None:
        return

    plan = route_refuel_plan(track, route, fuel)
    if not plan.is_feasible:
        report.fail(f"no feasible refuel plan: {plan.reason}")


def estimated_race_time(track: Track, fuel: FuelRules) -> float | None:
    """Driving time on the quickest race route at normal speed, plus refuelling stops.
    Road events are left out, so a real race runs a few percent longer."""
    route = race_route(track, time_cost)
    if route is None:
        return None

    total = 0.0
    for edge_id in route:
        total += track.graph.edges[edge_id].base_time

    plan = route_refuel_plan(track, route, fuel)
    if plan.is_feasible:
        total += plan.total_stop_time

    return total


def check_race_time(
    track: Track, fuel: FuelRules, limits: ValidatorLimits, report: ValidationReport
) -> None:
    """The race ends at a hard cap while nobody has finished, so a lap must leave room."""
    estimate = estimated_race_time(track, fuel)
    if estimate is None or estimate <= limits.max_race_seconds:
        return

    limit = limits.max_race_seconds
    report.fail(f"estimated race time {estimate:.0f} s, over the {limit:.0f} s limit")


def preset_models(track: Track, fuel: FuelRules, presets: PresetBook) -> dict[str, CostModel]:
    if track.reference:
        reference = reference_from_dict(track.reference)
    else:
        reference = reference_values(track.graph, presets.terms)

    models = {}
    for name in presets.presets:
        models[name] = presets.model(name, reference, fuel.difficulty_factor)

    return models


def check_preset_refuel(
    track: Track, fuel: FuelRules, presets: PresetBook, report: ValidationReport
) -> None:
    """Racers drive their preset's route, not the shortest one, so each must refuel too."""
    checkpoints = list(track.checkpoint_sequence)
    request = RouteRequest(
        track.start_vertex, checkpoints, track.lap_boundary_vertex, laps_remaining=track.laps
    )

    for name, model in preset_models(track, fuel, presets).items():
        route = plan_route(track.graph, request, model)
        if not route.is_feasible:
            continue

        plan = route_refuel_plan(track, route.route_edges(), fuel)
        if not plan.is_feasible:
            report.fail(f"no feasible refuel plan on the {name} route: {plan.reason}")


def refuel_inputs(track: Track, route: list[int], fuel: FuelRules) -> tuple[list, list[int]]:
    graph = track.graph
    here = track.start_vertex
    stops = [RouteStop(0, is_station(graph, here))]
    needs = []

    for edge_id in route:
        edge = graph.edges[edge_id]
        needs.append(fuel_units(edge, fuel))

        here = edge.other(here)
        stops.append(RouteStop(len(stops), is_station(graph, here)))

    return stops, needs


def is_station(graph: Graph, vertex_id: int) -> bool:
    vertex = graph.vertices[vertex_id]

    return vertex.type == VertexType.FUEL_STATION and vertex.active
