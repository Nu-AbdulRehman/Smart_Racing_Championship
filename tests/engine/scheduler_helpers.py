"""A small road network for effect and scheduler tests."""

from srace.core.graph import Edge, Graph, Vertex, VertexType


def small_graph() -> Graph:
    """Roads 1-3 join vertices 0, 10 and 11; road 3 is a shortcut.
    Vertex 10 is a fuel station and vertex 11 a nitro pickup that starts inactive."""
    graph = Graph()
    graph.add_vertex(Vertex(0, 0.0, 0.0, VertexType.START))
    graph.add_vertex(Vertex(10, 100.0, 0.0, VertexType.FUEL_STATION))
    graph.add_vertex(Vertex(11, 100.0, 100.0, VertexType.NITRO_PICKUP, active=False))

    graph.add_edge(Edge(1, 0, 10, 100.0, 10.0, 3))
    graph.add_edge(Edge(2, 10, 11, 100.0, 10.0, 3, difficulty=2))
    graph.add_edge(Edge(3, 0, 11, 150.0, 12.0, 4, is_shortcut=True))

    return graph
