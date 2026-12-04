"""Road layout steps of the generator: seeded points, k-nearest candidates, extra roads, shortcuts.
Every random choice goes through the rng passed in, so a seed always gives the same layout."""

import math
import random

from srace.algorithms.heap import MinHeap
from srace.algorithms.traversal import bfs, components, undirected_exits
from srace.core.graph import Edge, Graph, Vertex


def scatter_points(rng: random.Random, area: dict, points: dict) -> Graph:
    """Dart-throwing Poisson-disc sampling: keep a random point only if no kept point is near."""
    graph = Graph()
    low_x, high_x = area["margin"], area["width"] - area["margin"]
    low_y, high_y = area["margin"], area["height"] - area["margin"]

    for _try in range(points["max_tries"]):
        if graph.vertex_count() == points["count"]:
            break

        x = round(rng.uniform(low_x, high_x), 1)
        y = round(rng.uniform(low_y, high_y), 1)
        if is_far_enough(graph, x, y, points["min_distance"]):
            graph.add_vertex(Vertex(graph.vertex_count(), x, y))

    return graph


def is_far_enough(graph: Graph, x: float, y: float, min_distance: float) -> bool:
    for vertex in graph.vertices.values():
        if math.hypot(vertex.x - x, vertex.y - y) < min_distance:
            return False

    return True


def straight(graph: Graph, u: int, v: int) -> float:
    first = graph.vertices[u]
    second = graph.vertices[v]

    return math.hypot(second.x - first.x, second.y - first.y)


def make_road(graph: Graph, edge_id: int, u: int, v: int) -> Edge:
    """A placeholder road; length, time and fuel are set when the final graph is built."""
    length = straight(graph, u, v)

    return Edge(edge_id, u, v, length, length, 0)


def nearest_vertices(graph: Graph, vertex_id: int, k: int) -> list[int]:
    """The k closest other vertices, nearest first, ties by vertex id."""
    heap = MinHeap()

    for other_id in graph.vertices:
        if other_id != vertex_id:
            heap.push((straight(graph, vertex_id, other_id), other_id))

    nearest = []
    while len(nearest) < k and not heap.is_empty():
        _length, other_id = heap.pop()
        nearest.append(other_id)

    return nearest


def candidate_roads(graph: Graph, k: int) -> list[Edge]:
    """Each vertex joined to its k nearest neighbours, then components bridged together."""
    roads: list[Edge] = []
    seen_pairs: set[tuple[int, int]] = set()

    for vertex_id in graph.vertices:
        for other_id in nearest_vertices(graph, vertex_id, k):
            add_pair(graph, roads, seen_pairs, vertex_id, other_id)

    connect_components(graph, roads, seen_pairs)

    return roads


def add_pair(graph: Graph, roads: list[Edge], seen_pairs: set, u: int, v: int) -> None:
    pair = (min(u, v), max(u, v))
    if pair in seen_pairs:
        return

    seen_pairs.add(pair)
    roads.append(make_road(graph, len(roads), pair[0], pair[1]))


def connect_components(graph: Graph, roads: list[Edge], seen_pairs: set) -> None:
    """Joins every component to the growing main one by its shortest possible road."""
    sketch = Graph()
    for vertex in graph.vertices.values():
        sketch.add_vertex(Vertex(vertex.id, vertex.x, vertex.y))
    for road in roads:
        sketch.add_edge(Edge(road.id, road.u, road.v, road.distance, road.distance, 0))

    groups = components(sketch)
    joined = list(groups[0]) if groups else []

    for group in groups[1:]:
        u, v = closest_pair(graph, joined, group)
        add_pair(graph, roads, seen_pairs, u, v)
        joined.extend(group)


def closest_pair(graph: Graph, first: list[int], second: list[int]) -> tuple[int, int]:
    best = (math.inf, first[0], second[0])

    for u in first:
        for v in second:
            length = straight(graph, u, v)
            if length < best[0]:
                best = (length, u, v)

    return best[1], best[2]


def degree(graph: Graph, vertex_id: int) -> int:
    return len(undirected_exits(graph, vertex_id))


def can_join(graph: Graph, u: int, v: int, reserved: list[int], max_degree: int) -> bool:
    if u == v or u in reserved or v in reserved:
        return False

    return degree(graph, u) < max_degree and degree(graph, v) < max_degree


def add_extra_roads(
    graph: Graph, spare: list[Edge], rng: random.Random, settings: dict, reserved: list[int]
) -> None:
    """Adds 20-30% more roads from the unused candidates, so the tree gains cycles."""
    wanted = round(
        graph.edge_count() * rng.uniform(settings["min_fraction"], settings["max_fraction"])
    )
    options = list(spare)
    rng.shuffle(options)
    added = 0

    for road in options:
        if added == wanted:
            return

        if can_join(graph, road.u, road.v, reserved, settings["max_degree"]):
            graph.add_edge(make_road(graph, graph.edge_count(), road.u, road.v))
            added += 1


def add_shortcuts(
    graph: Graph, rng: random.Random, settings: dict, max_degree: int, reserved: list[int]
) -> list[int]:
    """Short new roads between vertices that are far apart by road; returns their edge ids."""
    order = list(graph.vertices)
    rng.shuffle(order)
    shortcuts: list[int] = []

    for u in order:
        hops = bfs(graph, u).dist_edges
        for v in order:
            if len(shortcuts) == settings["count"]:
                return shortcuts

            if is_shortcut_pair(graph, u, v, hops, settings, max_degree, reserved):
                shortcuts.append(graph.edge_count())
                graph.add_edge(make_road(graph, graph.edge_count(), u, v))
                hops = bfs(graph, u).dist_edges

    return shortcuts


def is_shortcut_pair(
    graph: Graph,
    u: int,
    v: int,
    hops: dict[int, int],
    settings: dict,
    max_degree: int,
    reserved: list[int],
) -> bool:
    if not can_join(graph, u, v, reserved, max_degree):
        return False

    if straight(graph, u, v) > settings["max_length"]:
        return False

    return hops.get(v, math.inf) >= settings["min_graph_gap"]
