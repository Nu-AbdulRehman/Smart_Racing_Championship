"""Small graph builders and brute-force oracles shared by the algorithm tests."""

import math
import random

from srace.core.graph import Edge, Graph, Vertex


def build_graph(vertex_count: int, edge_list: list[tuple], directed: bool = False) -> Graph:
    """edge_list holds (u, v) or (u, v, distance); vertices sit on a line 1 unit apart."""
    graph = Graph()

    for vertex_id in range(vertex_count):
        graph.add_vertex(Vertex(vertex_id, float(vertex_id), 0.0))

    for edge_id, item in enumerate(edge_list):
        u, v = item[0], item[1]
        distance = item[2] if len(item) > 2 else float(abs(u - v)) + 1.0
        graph.add_edge(Edge(edge_id, u, v, distance, distance, 1, directed=directed))

    return graph


def random_graph(rng: random.Random, vertex_count: int, edge_count: int, directed: bool) -> Graph:
    """Random points in a 100x100 square; road length is the straight line times 1 to 2."""
    graph = Graph()

    for vertex_id in range(vertex_count):
        graph.add_vertex(Vertex(vertex_id, rng.uniform(0, 100), rng.uniform(0, 100)))

    for edge_id in range(edge_count):
        u = rng.randrange(vertex_count)
        v = rng.randrange(vertex_count)
        start, end = graph.vertices[u], graph.vertices[v]

        straight = math.hypot(end.x - start.x, end.y - start.y)
        distance = straight * rng.uniform(1.0, 2.0)
        fuel = rng.randint(0, 9)
        edge = Edge(edge_id, u, v, distance, distance / rng.uniform(5, 20), fuel, directed=directed)
        edge.difficulty = rng.randint(1, 5)
        graph.add_edge(edge)

    return graph


def unit_distances(graph: Graph, source: int) -> dict[int, int]:
    """Bellman-Ford with unit weights: the oracle for BFS edge counts."""
    distance = {source: 0}

    for _ in range(graph.vertex_count()):
        for vertex in list(distance):
            for _edge, other in graph.neighbors(vertex):
                if other not in distance or distance[vertex] + 1 < distance[other]:
                    distance[other] = distance[vertex] + 1

    return distance


def weak_component_count(graph: Graph, skip_edge: int | None = None) -> int:
    """Union-find over every edge with direction ignored."""
    parent = {vertex_id: vertex_id for vertex_id in graph.vertices}

    def root(vertex: int) -> int:
        while parent[vertex] != vertex:
            vertex = parent[vertex]
        return vertex

    for edge in graph.edges.values():
        if edge.id != skip_edge:
            parent[root(edge.u)] = root(edge.v)

    return len({root(vertex_id) for vertex_id in graph.vertices})
