"""Graph facts the Track Explorer shows: reachability, dead ends, a cycle and search effort.
Pure functions over the graph; nothing here changes the track."""

import math
from dataclasses import dataclass

from srace.algorithms.routing import RouteOption, compare_routes
from srace.algorithms.shortest_path import astar, dijkstra, make_heuristic
from srace.algorithms.traversal import bfs, dead_ends, find_cycle
from srace.core.cost import CostModel, astar_ratio
from srace.core.graph import Graph
from srace.core.track_io import Track
from srace.ui.track_paint import edge_points


@dataclass(slots=True, frozen=True)
class SearchCounts:
    """How hard A* and Dijkstra worked for the same source, target and preset."""

    astar_expanded: int
    dijkstra_expanded: int
    astar_cost: float
    dijkstra_cost: float


def reachable_from(graph: Graph, source: int) -> set[int]:
    """Every vertex BFS reaches from source over open roads."""
    return set(bfs(graph, source).parent)


def track_dead_ends(track: Track) -> list[int]:
    return dead_ends(track.graph, track.lap_boundary_vertex, start=track.start_vertex)


def cycle_edges(graph: Graph) -> list[int]:
    cycle = find_cycle(graph)
    if cycle is None:
        return []

    return cycle


def search_counts(graph: Graph, source: int, target: int, model: CostModel) -> SearchCounts:
    cost_fn = model.cost_fn(graph)
    heuristic = make_heuristic(graph, target, astar_ratio(graph, model))

    guided = astar(graph, source, target, cost_fn, heuristic)
    plain = dijkstra(graph, source, target, cost_fn)

    return SearchCounts(guided.expanded, plain.expanded, guided.cost, plain.cost)


def distinct_routes(
    track: Track, target: int, models: dict[str, CostModel], max_steps: int | None
) -> int:
    options = compare_routes(track.graph, track.start_vertex, target, models, max_steps=max_steps)

    return len(options)


def most_contested_target(
    track: Track, models: dict[str, CostModel], max_steps: int | None = None
) -> int:
    """The checkpoint whose route from the start differs most between presets.
    The first one wins a tie, so the choice is the same every time."""
    best_target = track.checkpoint_sequence[0]
    best_count = -1

    for target in track.checkpoint_sequence:
        count = distinct_routes(track, target, models, max_steps)
        if count > best_count:
            best_target = target
            best_count = count

    return best_target


def option_with_label(options: list[RouteOption], label: str) -> RouteOption | None:
    for option in options:
        if label in option.labels:
            return option

    return None


def segment_distance(point: tuple[float, float], start, end) -> float:
    """Distance from point to the segment start-end."""
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length_squared = dx * dx + dy * dy

    if length_squared == 0:
        return math.dist(point, start)

    t = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length_squared
    t = max(0.0, min(1.0, t))

    return math.dist(point, (start[0] + t * dx, start[1] + t * dy))


def nearest_edge(graph: Graph, point: tuple[float, float], radius: float) -> int | None:
    """The road closest to a world point, if one lies within radius; lower id wins a tie."""
    best_id = None
    best_distance = radius

    for edge_id in sorted(graph.edges):
        line = edge_points(graph, graph.edges[edge_id])

        for index in range(len(line) - 1):
            gap = segment_distance(point, line[index], line[index + 1])
            if gap < best_distance:
                best_id = edge_id
                best_distance = gap

    return best_id


def nearest_vertex(graph: Graph, point: tuple[float, float], radius: float) -> int | None:
    best_id = None
    best_distance = radius

    for vertex_id in sorted(graph.vertices):
        vertex = graph.vertices[vertex_id]
        gap = math.dist(point, (vertex.x, vertex.y))

        if gap < best_distance:
            best_id = vertex_id
            best_distance = gap

    return best_id
