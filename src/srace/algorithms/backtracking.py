"""Backtracking placement of checkpoints, fuel stations, nitro pickups and obstacles.
Each choice is tried, checked against named pruning rules, and undone if the rest fails."""

import random
from dataclasses import dataclass, field

from srace.algorithms.traversal import bfs
from srace.core.graph import Graph
from srace.core.instrumentation import Counters, Tracer, record

RULE_USED = "vertex already used"
RULE_GAP = "checkpoint gap out of range"
RULE_NO_RETURN = "no way back to start"
RULE_FUEL_GAP = "fuel stations more than max legs apart"
RULE_BRIDGE = "obstacle on a bridge or shortcut"
RULE_OBSTACLE_GAP = "obstacles closer than 2 edges"


@dataclass(slots=True)
class PlacementConstraints:
    start_vertex: int
    checkpoint_count: int
    checkpoint_min_gap: int
    checkpoint_max_gap: int
    max_fuel_gap_legs: int
    nitro_count: int
    obstacle_count: int
    max_steps: int
    reserved_vertices: list[int] = field(default_factory=list)
    forbidden_obstacle_edges: list[int] = field(default_factory=list)


@dataclass(slots=True)
class Placement:
    """route_vertices and route_legs describe one lap: route_legs[i] is the leg of vertex i."""

    checkpoints: list[int]
    route_vertices: list[int]
    route_legs: list[int]
    route_edges: list[int] = field(default_factory=list)
    fuel_stations: list[int] = field(default_factory=list)
    nitro_pickups: list[int] = field(default_factory=list)
    obstacles: list[int] = field(default_factory=list)


@dataclass(slots=True)
class SearchBudget:
    """Caps the exponential worst case; running out counts as failure."""

    steps_left: int
    rng: random.Random
    counters: Counters | None = None
    tracer: Tracer | None = None

    def spend(self) -> bool:
        self.steps_left -= 1
        return self.steps_left >= 0

    def note(self, action: str, target: int, rule: str = "") -> None:
        if self.counters is not None or self.tracer is not None:
            payload = {"action": action, "target": target, "rule": rule}
            record("visit", payload, self.counters, self.tracer)


def place(
    graph: Graph,
    constraints: PlacementConstraints,
    rng: random.Random,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> Placement | None:
    """Checkpoints, then fuel stations, nitro and obstacles; None if no placement fits.
    Exponential in the worst case, bounded by constraints.max_steps."""
    budget = SearchBudget(constraints.max_steps, rng, counters, tracer)

    checkpoints = place_checkpoints(graph, constraints, budget, [])
    if checkpoints is None:
        return None

    placement = lap_route(graph, constraints.start_vertex, checkpoints)
    stations = place_stations(placement, constraints, budget, [])
    if stations is None:
        return None

    placement.fuel_stations = stations
    placement.nitro_pickups = pick_nitro(graph, placement, constraints, rng)

    options = shuffled_edges(graph, rng)
    obstacles = place_obstacles(graph, constraints, budget, options, [], 0)
    if obstacles is None:
        return None

    placement.obstacles = obstacles

    return placement


def is_free(vertex_id: int, constraints: PlacementConstraints, used: list[int]) -> bool:
    if vertex_id == constraints.start_vertex or vertex_id in used:
        return False

    return vertex_id not in constraints.reserved_vertices


def place_checkpoints(
    graph: Graph,
    constraints: PlacementConstraints,
    budget: SearchBudget,
    chosen: list[int],
) -> list[int] | None:
    if len(chosen) == constraints.checkpoint_count:
        if constraints.start_vertex in bfs(graph, chosen[-1]).dist_edges:
            return chosen

        budget.note("reject", chosen[-1], RULE_NO_RETURN)
        return None

    here = chosen[-1] if chosen else constraints.start_vertex
    for candidate in gap_candidates(graph, here, constraints, budget.rng):
        if not budget.spend():
            return None

        if not is_free(candidate, constraints, chosen):
            budget.note("reject", candidate, RULE_USED)
            continue

        chosen.append(candidate)
        budget.note("try", candidate)
        if place_checkpoints(graph, constraints, budget, chosen) is not None:
            return chosen

        chosen.pop()

    return None


def gap_candidates(
    graph: Graph, here: int, constraints: PlacementConstraints, rng: random.Random
) -> list[int]:
    """Vertices whose fewest-edge distance from here lies within the checkpoint gap range."""
    distances = bfs(graph, here).dist_edges
    candidates = []

    for vertex_id, depth in distances.items():
        if constraints.checkpoint_min_gap <= depth <= constraints.checkpoint_max_gap:
            candidates.append(vertex_id)

    rng.shuffle(candidates)

    return candidates


def lap_route(graph: Graph, start: int, checkpoints: list[int]) -> Placement:
    """Fewest-edge path start -> c1 -> ... -> cn -> start, with each vertex's leg number."""
    placement = Placement(list(checkpoints), [start], [0])
    stops = checkpoints + [start]
    here = start

    for leg, target in enumerate(stops):
        search = bfs(graph, here, target)
        for vertex_id in search.path_to(target)[1:]:
            placement.route_vertices.append(vertex_id)
            placement.route_legs.append(leg)
            placement.route_edges.append(search.parent_edge[vertex_id])

        here = target

    return placement


def legs_by_vertex(placement: Placement, constraints: PlacementConstraints) -> dict:
    """Every leg each free, non-checkpoint route vertex appears in, in route order."""
    legs: dict[int, list[int]] = {}

    for index, vertex_id in enumerate(placement.route_vertices):
        if vertex_id in placement.checkpoints or not is_free(vertex_id, constraints, []):
            continue

        leg = placement.route_legs[index]
        if leg not in legs.setdefault(vertex_id, []):
            legs[vertex_id].append(leg)

    return legs


def first_uncovered_window(served: list[bool], max_gap: int) -> int | None:
    """Start of the first run of max_gap legs (wrapping into the next lap) with no station."""
    leg_count = len(served)

    for first in range(leg_count):
        is_covered = False
        for offset in range(max_gap):
            if served[(first + offset) % leg_count]:
                is_covered = True

        if not is_covered:
            return first

    return None


def served_legs(leg_count: int, legs: dict, chosen: list[int]) -> list[bool]:
    served = [False] * leg_count

    for vertex_id in chosen:
        for leg in legs[vertex_id]:
            served[leg] = True

    return served


def window_options(legs: dict, window: int, leg_count: int, max_gap: int, chosen: list) -> list:
    window_legs = []
    for offset in range(max_gap):
        window_legs.append((window + offset) % leg_count)

    options = []
    for vertex_id, vertex_legs in legs.items():
        if vertex_id in chosen:
            continue

        for leg in vertex_legs:
            if leg in window_legs and vertex_id not in options:
                options.append(vertex_id)

    return options


def place_stations(
    placement: Placement,
    constraints: PlacementConstraints,
    budget: SearchBudget,
    chosen: list[int],
) -> list[int] | None:
    """Covers every window of max_gap legs with a station. Any valid placement must cover
    the first uncovered window, so trying only its vertices keeps the search complete."""
    legs = legs_by_vertex(placement, constraints)
    leg_count = len(placement.checkpoints) + 1
    max_gap = constraints.max_fuel_gap_legs

    window = first_uncovered_window(served_legs(leg_count, legs, chosen), max_gap)
    if window is None:
        return chosen

    options = window_options(legs, window, leg_count, max_gap, chosen)
    budget.rng.shuffle(options)
    if not options:
        budget.note("reject", window, RULE_FUEL_GAP)

    for vertex_id in options:
        if not budget.spend():
            return None

        chosen.append(vertex_id)
        budget.note("try", vertex_id)
        if place_stations(placement, constraints, budget, chosen) is not None:
            return chosen

        chosen.pop()

    return None


def pick_nitro(
    graph: Graph, placement: Placement, constraints: PlacementConstraints, rng: random.Random
) -> list[int]:
    """Nitro sits on free route vertices; no rule can fail here, so no backtracking."""
    used = placement.checkpoints + placement.fuel_stations
    options = []

    for vertex_id in placement.route_vertices:
        if vertex_id not in options and is_free(vertex_id, constraints, used):
            options.append(vertex_id)

    rng.shuffle(options)

    return options[: constraints.nitro_count]


def shuffled_edges(graph: Graph, rng: random.Random) -> list[int]:
    edge_ids = list(graph.edges)
    rng.shuffle(edge_ids)

    return edge_ids


def place_obstacles(
    graph: Graph,
    constraints: PlacementConstraints,
    budget: SearchBudget,
    options: list[int],
    chosen: list[int],
    first_index: int,
) -> list[int] | None:
    """Chooses obstacles as a combination: each level only looks past the previous pick."""
    if len(chosen) == constraints.obstacle_count:
        return chosen

    for index in range(first_index, len(options)):
        edge_id = options[index]
        if not budget.spend():
            return None

        rule = obstacle_rule_broken(graph, edge_id, constraints, chosen)
        if rule:
            budget.note("reject", edge_id, rule)
            continue

        chosen.append(edge_id)
        budget.note("try", edge_id)
        if place_obstacles(graph, constraints, budget, options, chosen, index + 1) is not None:
            return chosen

        chosen.pop()

    return None


def obstacle_rule_broken(
    graph: Graph, edge_id: int, constraints: PlacementConstraints, chosen: list[int]
) -> str:
    """Name of the first pruning rule this obstacle breaks, or "" if it fits."""
    if edge_id in constraints.forbidden_obstacle_edges:
        return RULE_BRIDGE

    edge = graph.edges[edge_id]
    for other_id in chosen:
        other = graph.edges[other_id]
        if edge.u in (other.u, other.v) or edge.v in (other.u, other.v):
            return RULE_OBSTACLE_GAP

    return ""
