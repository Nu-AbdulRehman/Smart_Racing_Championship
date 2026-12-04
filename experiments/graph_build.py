"""Turns the plain graph data from gen_inputs into the game's Graph for experiments 1 and 2.
Road speed and fuel rate come from config/generator.json, as for generated circuits."""

import json
import math
from pathlib import Path

from srace.core.graph import Edge, Graph, Vertex

ROOT = Path(__file__).resolve().parents[1]
ROADS = json.loads((ROOT / "config" / "generator.json").read_text(encoding="utf-8"))["roads"]


def graph_from_data(data: dict) -> Graph:
    """Undirected roads of difficulty 1, so time and fuel scale with length."""
    graph = Graph()
    speed = ROADS["speed_by_difficulty"][0]

    for vertex_id, (x, y) in enumerate(data["points"]):
        graph.add_vertex(Vertex(vertex_id, x, y))

    for edge_id, (u, v, length) in enumerate(data["edges"]):
        # gen_inputs rounds lengths to 3 places, which could dip under the straight line.
        start, end = data["points"][u], data["points"][v]
        distance = max(length, math.dist(start, end))

        fuel = max(1, round(distance * ROADS["fuel_per_distance"]))
        graph.add_edge(Edge(edge_id, u, v, distance, distance / speed, fuel))

    return graph
