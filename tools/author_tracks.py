"""Builds the three hand-made circuits from the road tables in tools/circuits.py.
Fills in lengths, times, fuel, reference values, opponent routes and checks each circuit."""

import argparse
import math
from pathlib import Path

from circuits import CIRCUITS

from srace.algorithms.shortest_path import dijkstra
from srace.algorithms.track_generator import load_generator_settings
from srace.algorithms.track_validator import load_limits, validate_track
from srace.core.cost import load_presets, reference_values
from srace.core.graph import Edge, EdgeStatus, Graph, Vertex, VertexType
from srace.core.rules import load_rules
from srace.core.track_io import Track, save_track

ROOT = Path(__file__).resolve().parents[1]
TRACKS_DIR = ROOT / "data" / "tracks"


def build_graph(spec: dict, roads_config: dict) -> Graph:
    graph = Graph()

    for vertex_id, (x, y, type_name) in enumerate(spec["vertices"]):
        graph.add_vertex(Vertex(vertex_id, float(x), float(y), VertexType(type_name)))

    for edge_id, road in enumerate(spec["roads"]):
        graph.add_edge(build_edge(graph, edge_id, road, spec, roads_config))

    for order, vertex_id in enumerate(spec["checkpoints"], start=1):
        graph.vertices[vertex_id].checkpoint_order = order

    return graph


def build_edge(graph: Graph, edge_id: int, road: tuple, spec: dict, roads_config: dict) -> Edge:
    """road is (u, v, difficulty, options); options may set curve, speed, shortcut,
    one_way and obstacle."""
    u, v, difficulty, options = road
    start, end = graph.vertices[u], graph.vertices[v]
    straight = math.hypot(end.x - start.x, end.y - start.y)

    # Round up so a road is never shorter than its straight line.
    distance = math.ceil(straight * options.get("curve", 1.05) * 10) / 10
    base_speed = options.get("speed", roads_config["speed_by_difficulty"][difficulty - 1])
    speed = base_speed * spec.get("speed_factor", 1.0)
    fuel_rate = roads_config["fuel_per_distance"] * spec.get("fuel_factor", 1.0)

    return Edge(
        edge_id,
        u,
        v,
        distance,
        round(distance / speed, 2),
        max(1, round(distance * fuel_rate)),
        difficulty,
        is_shortcut=options.get("shortcut", False),
        directed=options.get("one_way", False),
        obstacle_penalty=options.get("obstacle", 0.0),
    )


def distance_cost(edge: Edge) -> float:
    return edge.distance


def main_route(graph: Graph, start: int, checkpoints: list[int]) -> list[int]:
    """Shortest-distance lap through every checkpoint in order: Opponent 1's fixed route."""
    route = []
    here = start

    for target in checkpoints + [start]:
        route.extend(dijkstra(graph, here, target, distance_cost).path_edges)
        here = target

    return route


def detours(graph: Graph, start: int, route: list[int]) -> dict[str, list[int]]:
    """For each route edge, the shortest way round it if it is blocked, from where the route
    first enters the edge. A later crossing the other way drives the detour backwards."""
    found = {}
    here = start

    for edge_id in route:
        edge = graph.edges[edge_id]
        target = edge.other(here)

        if str(edge_id) in found:
            here = target
            continue

        graph.set_edge_status(edge_id, EdgeStatus.BLOCKED)
        around = dijkstra(graph, here, target, distance_cost)
        graph.set_edge_status(edge_id, EdgeStatus.OPEN)

        if around.is_found:
            found[str(edge_id)] = around.path_edges
        here = target

    return found


def build_track(spec: dict, laps: int, roads_config: dict, terms) -> Track:
    graph = build_graph(spec, roads_config)
    route = main_route(graph, spec["start"], spec["checkpoints"])
    reference = reference_values(graph, terms)

    return Track(
        name=spec["name"],
        seed=0,
        graph=graph,
        laps=laps,
        start_vertex=spec["start"],
        lap_boundary_vertex=spec["start"],
        checkpoint_sequence=list(spec["checkpoints"]),
        opponent_routes={"main": route, "detours": detours(graph, spec["start"], route)},
        event_script=list(spec["events"]),
        reference={"distance": reference.distance, "time": reference.time, "fuel": reference.fuel},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the hand-made circuits.")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()

    rules = load_rules()
    roads_config = load_generator_settings()["roads"]
    presets = load_presets()
    limits = load_limits()

    for file_name, spec in CIRCUITS.items():
        track = build_track(spec, rules.race.laps, roads_config, presets.terms)
        report = validate_track(track, limits, rules.fuel, presets=presets)
        print(f"{file_name}: {'valid' if report.ok else 'INVALID ' + '; '.join(report.reasons)}")

        if report.ok and not args.check_only:
            save_track(track, TRACKS_DIR / file_name)


if __name__ == "__main__":
    main()
