"""Loads and saves circuit JSON files, checking the schema and the geometry on the way in.
Playability (track_validator) runs one layer up, because core never imports algorithms."""

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from srace.core.graph import Edge, EdgeStatus, Graph, Vertex, VertexType

# Field name -> accepted JSON types. Optional fields get defaults in the builders below.
TRACK_SCHEMA = {
    "name": (str,),
    "seed": (int,),
    "laps": (int,),
    "start_vertex": (int,),
    "lap_boundary_vertex": (int,),
    "checkpoint_sequence": (list,),
    "vertices": (list,),
    "edges": (list,),
}
VERTEX_SCHEMA = {"id": (int,), "x": (int, float), "y": (int, float), "type": (str,)}
EDGE_SCHEMA = {
    "id": (int,),
    "u": (int,),
    "v": (int,),
    "distance": (int, float),
    "base_time": (int, float),
    "fuel_cost": (int, float),
}
LENGTH_TOLERANCE = 1e-6


class TrackFormatError(ValueError):
    """Raised when a track file breaks the schema or the geometry rules."""


@dataclass(slots=True)
class Track:
    name: str
    seed: int
    graph: Graph
    laps: int
    start_vertex: int
    lap_boundary_vertex: int
    checkpoint_sequence: list[int]
    opponent_routes: dict[str, Any] = field(default_factory=dict)
    event_script: list[dict[str, Any]] = field(default_factory=list)
    reference: dict[str, float] = field(default_factory=dict)


def check_fields(record: dict[str, Any], schema: dict[str, tuple], where: str) -> None:
    if not isinstance(record, dict):
        raise TrackFormatError(f"{where}: expected an object")

    for name, types in schema.items():
        if name not in record:
            raise TrackFormatError(f"{where}: missing field '{name}'")

        # bool is a subclass of int in Python, so reject it explicitly.
        value = record[name]
        if isinstance(value, bool) or not isinstance(value, types):
            raise TrackFormatError(f"{where}: field '{name}' has the wrong type")


def round_half_up(value: float) -> int:
    return int(math.floor(value + 0.5))


def vertex_from_dict(raw: dict[str, Any]) -> Vertex:
    check_fields(raw, VERTEX_SCHEMA, f"vertex {raw.get('id')}")

    try:
        vertex_type = VertexType(raw["type"])
    except ValueError as error:
        raise TrackFormatError(f"vertex {raw['id']}: unknown type '{raw['type']}'") from error

    return Vertex(
        id=raw["id"],
        x=float(raw["x"]),
        y=float(raw["y"]),
        type=vertex_type,
        checkpoint_order=raw.get("checkpoint_order"),
        active=raw.get("active", True),
    )


def edge_from_dict(raw: dict[str, Any]) -> Edge:
    check_fields(raw, EDGE_SCHEMA, f"edge {raw.get('id')}")

    polyline = []
    for point in raw.get("polyline", []):
        polyline.append((float(point[0]), float(point[1])))

    return Edge(
        id=raw["id"],
        u=raw["u"],
        v=raw["v"],
        distance=float(raw["distance"]),
        base_time=float(raw["base_time"]),
        fuel_cost=round_half_up(raw["fuel_cost"]),
        difficulty=raw.get("difficulty", 1),
        status=EdgeStatus(raw.get("status", "open")),
        is_shortcut=raw.get("is_shortcut", False),
        directed=raw.get("directed", False),
        polyline=polyline,
        obstacle_penalty=float(raw.get("obstacle_penalty", 0.0)),
    )


def straight_line(graph: Graph, edge: Edge) -> float:
    start = graph.vertices[edge.u]
    end = graph.vertices[edge.v]

    return math.hypot(end.x - start.x, end.y - start.y)


def check_geometry(graph: Graph) -> None:
    """Road length must be at least the straight line, or the A* heuristic breaks."""
    for edge in graph.edges.values():
        if edge.distance + LENGTH_TOLERANCE < straight_line(graph, edge):
            raise TrackFormatError(f"edge {edge.id}: distance is shorter than the straight line")

        if edge.distance < 0 or edge.base_time < 0 or edge.fuel_cost < 0:
            raise TrackFormatError(f"edge {edge.id}: negative distance, time or fuel")

        if not 0.0 <= edge.obstacle_penalty <= 1.0:
            raise TrackFormatError(f"edge {edge.id}: obstacle_penalty must be in [0, 1]")


def build_graph(raw: dict[str, Any]) -> Graph:
    graph = Graph()

    for raw_vertex in raw["vertices"]:
        graph.add_vertex(vertex_from_dict(raw_vertex))

    for raw_edge in raw["edges"]:
        try:
            graph.add_edge(edge_from_dict(raw_edge))
        except ValueError as error:
            raise TrackFormatError(str(error)) from error

    check_geometry(graph)

    return graph


def check_references(raw: dict[str, Any], graph: Graph) -> None:
    named_vertices = [raw["start_vertex"], raw["lap_boundary_vertex"]]
    named_vertices.extend(raw["checkpoint_sequence"])

    for vertex_id in named_vertices:
        if vertex_id not in graph.vertices:
            raise TrackFormatError(f"track names unknown vertex {vertex_id}")

    if raw["laps"] < 1:
        raise TrackFormatError("a track needs at least one lap")


def track_from_dict(raw: dict[str, Any]) -> Track:
    check_fields(raw, TRACK_SCHEMA, "track")

    graph = build_graph(raw)
    check_references(raw, graph)

    return Track(
        name=raw["name"],
        seed=raw["seed"],
        graph=graph,
        laps=raw["laps"],
        start_vertex=raw["start_vertex"],
        lap_boundary_vertex=raw["lap_boundary_vertex"],
        checkpoint_sequence=list(raw["checkpoint_sequence"]),
        opponent_routes=dict(raw.get("opponent_routes", {})),
        event_script=list(raw.get("event_script", [])),
        reference=dict(raw.get("reference", {})),
    )


def load_track(path: Path) -> Track:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))

    return track_from_dict(raw)


def vertex_to_dict(vertex: Vertex) -> dict[str, Any]:
    return {
        "id": vertex.id,
        "x": vertex.x,
        "y": vertex.y,
        "type": vertex.type.value,
        "checkpoint_order": vertex.checkpoint_order,
        "active": vertex.active,
    }


def edge_to_dict(edge: Edge) -> dict[str, Any]:
    polyline = []
    for point in edge.polyline:
        polyline.append([point[0], point[1]])

    return {
        "id": edge.id,
        "u": edge.u,
        "v": edge.v,
        "distance": edge.distance,
        "base_time": edge.base_time,
        "fuel_cost": edge.fuel_cost,
        "difficulty": edge.difficulty,
        "status": edge.status.value,
        "is_shortcut": edge.is_shortcut,
        "directed": edge.directed,
        "polyline": polyline,
        "obstacle_penalty": edge.obstacle_penalty,
    }


def track_to_dict(track: Track) -> dict[str, Any]:
    vertices = []
    for vertex in track.graph.vertices.values():
        vertices.append(vertex_to_dict(vertex))

    edges = []
    for edge in track.graph.edges.values():
        edges.append(edge_to_dict(edge))

    return {
        "name": track.name,
        "seed": track.seed,
        "laps": track.laps,
        "start_vertex": track.start_vertex,
        "lap_boundary_vertex": track.lap_boundary_vertex,
        "checkpoint_sequence": list(track.checkpoint_sequence),
        "reference": dict(track.reference),
        "vertices": vertices,
        "edges": edges,
        "opponent_routes": dict(track.opponent_routes),
        "event_script": list(track.event_script),
    }


def save_track(track: Track, path: Path) -> None:
    text = json.dumps(track_to_dict(track), indent=2)
    Path(path).write_text(text + "\n", encoding="utf-8")
