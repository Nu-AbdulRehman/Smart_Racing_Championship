import pytest

from srace.core.graph import Edge, EdgeStatus, Graph, Vertex


def make_graph() -> Graph:
    graph = Graph()

    for vertex_id in range(4):
        graph.add_vertex(Vertex(vertex_id, float(vertex_id), 0.0))

    graph.add_edge(Edge(0, 0, 1, 1.0, 1.0, 1))
    graph.add_edge(Edge(1, 1, 2, 1.0, 1.0, 1, directed=True))
    graph.add_edge(Edge(2, 2, 0, 2.0, 1.0, 1))

    return graph


def neighbor_ids(graph: Graph, vertex_id: int, include_blocked: bool = False) -> list[int]:
    found = []

    for _edge, other in graph.neighbors(vertex_id, include_blocked):
        found.append(other)

    return found


def test_single_vertex_has_no_neighbors():
    graph = Graph()
    graph.add_vertex(Vertex(7, 0.0, 0.0))

    assert neighbor_ids(graph, 7) == []
    assert graph.vertex_count() == 1


def test_undirected_edge_is_listed_at_both_ends():
    graph = make_graph()

    assert neighbor_ids(graph, 0) == [1, 2]
    assert neighbor_ids(graph, 2) == [0]


def test_directed_edge_only_leaves_its_tail():
    graph = make_graph()

    assert neighbor_ids(graph, 1) == [0, 2]
    assert 1 not in neighbor_ids(graph, 2)


def test_predecessors_follow_edge_direction():
    graph = make_graph()
    arriving = []

    for _edge, other in graph.predecessors(2):
        arriving.append(other)

    assert arriving == [1, 0]


def test_blocked_edge_is_skipped_unless_asked():
    graph = make_graph()
    graph.set_edge_status(0, EdgeStatus.BLOCKED)

    assert neighbor_ids(graph, 0) == [2]
    assert neighbor_ids(graph, 0, include_blocked=True) == [1, 2]

    graph.set_edge_status(0, EdgeStatus.OPEN)
    assert neighbor_ids(graph, 0) == [1, 2]


def test_restricted_edge_stays_routable():
    graph = make_graph()
    graph.set_edge_status(0, EdgeStatus.RESTRICTED)

    assert neighbor_ids(graph, 0) == [1, 2]


def test_vertex_activation_flag_toggles():
    graph = make_graph()

    graph.set_vertex_active(3, False)
    assert graph.vertices[3].active is False

    graph.set_vertex_active(3, True)
    assert graph.vertices[3].active is True


def test_effective_without_effects_uses_base_values():
    graph = make_graph()
    graph.edges[0].difficulty = 3
    graph.set_edge_status(0, EdgeStatus.BLOCKED)

    state = graph.effective(graph.edges[0])

    assert state.is_blocked
    assert state.difficulty == 3.0
    assert state.speed_cap is None


def test_duplicate_ids_and_unknown_vertices_are_rejected():
    graph = make_graph()

    with pytest.raises(ValueError):
        graph.add_vertex(Vertex(0, 0.0, 0.0))

    with pytest.raises(ValueError):
        graph.add_edge(Edge(0, 0, 1, 1.0, 1.0, 1))

    with pytest.raises(ValueError):
        graph.add_edge(Edge(9, 0, 42, 1.0, 1.0, 1))


def test_self_loop_is_listed_once():
    graph = Graph()
    graph.add_vertex(Vertex(0, 0.0, 0.0))
    graph.add_edge(Edge(0, 0, 0, 0.0, 0.0, 0))

    assert neighbor_ids(graph, 0) == [0]
