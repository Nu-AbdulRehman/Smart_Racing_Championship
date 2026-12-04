import itertools
import random
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from srace.algorithms.traversal import (
    bfs,
    bounded_simple_paths,
    bridges,
    components,
    dead_ends,
    dfs,
    find_cycle,
)
from srace.core.graph import EdgeStatus, VertexType
from srace.core.instrumentation import Counters, Tracer
from srace.core.track_io import load_track
from tests.algorithms.graph_helpers import (
    build_graph,
    random_graph,
    unit_distances,
    weak_component_count,
)

TINY_TRACK = Path(__file__).resolve().parents[1] / "data" / "tiny_track.json"
TRACKS = Path(__file__).resolve().parents[2] / "data" / "tracks"


def test_single_vertex():
    graph = build_graph(1, [])

    assert bfs(graph, 0).order == [0]
    assert dfs(graph, 0).order == [0]
    assert components(graph) == [[0]]
    assert find_cycle(graph) is None
    assert bridges(graph) == []


def test_bfs_prefers_fewest_edges_over_shorter_distance():
    # S=0, A=1, B=2, T=3: S-T is one long edge, S-A-B-T is three short ones.
    graph = build_graph(4, [(0, 1, 1.0), (1, 2, 1.0), (2, 3, 1.0), (0, 3, 50.0)])
    result = bfs(graph, 0, 3)

    assert result.dist_edges[3] == 1
    assert result.path_to(3) == [0, 3]


def test_unreachable_target_returns_cleanly():
    graph = build_graph(4, [(0, 1), (2, 3)])
    result = bfs(graph, 0, 3)

    assert 3 not in result.dist_edges
    assert result.path_to(3) is None
    assert bounded_simple_paths(graph, 0, 3) == []


def test_disconnected_components():
    graph = build_graph(5, [(0, 1), (2, 3)])

    assert components(graph) == [[0, 1], [2, 3], [4]]


def test_directed_edges_limit_reachability():
    graph = build_graph(3, [(0, 1), (1, 2)], directed=True)

    assert set(bfs(graph, 0).dist_edges) == {0, 1, 2}
    assert set(bfs(graph, 2).dist_edges) == {2}
    assert components(graph) == [[0, 1, 2]]


def test_blocked_edge_is_not_traversed():
    graph = build_graph(3, [(0, 1), (1, 2)])
    graph.set_edge_status(1, EdgeStatus.BLOCKED)

    assert 2 not in bfs(graph, 0).dist_edges


def test_branching_dfs_times_nest():
    graph = build_graph(5, [(0, 1), (0, 2), (1, 3), (1, 4)])
    result = dfs(graph, 0)

    assert result.order == [0, 1, 3, 4, 2]
    for vertex in range(1, 5):
        parent = result.parent[vertex]
        assert result.discovery[parent] < result.discovery[vertex]
        assert result.finish[vertex] < result.finish[parent]


def test_tree_has_no_cycle_but_triangle_does():
    tree = build_graph(4, [(0, 1), (1, 2), (1, 3)])
    triangle = build_graph(3, [(0, 1), (1, 2), (2, 0)])

    assert find_cycle(tree) is None
    assert sorted(find_cycle(triangle)) == [0, 1, 2]


def test_parallel_roads_form_a_cycle_but_one_road_does_not():
    assert find_cycle(build_graph(2, [(0, 1)])) is None
    assert sorted(find_cycle(build_graph(2, [(0, 1), (0, 1)]))) == [0, 1]


def test_directed_cycle_found_and_dag_has_none():
    dag = build_graph(4, [(0, 1), (0, 2), (1, 3), (2, 3)], directed=True)
    loop = build_graph(3, [(0, 1), (1, 2), (2, 0)], directed=True)

    assert find_cycle(dag) is None
    assert find_cycle(loop) == [0, 1, 2]


def mark(graph, vertex_id, vertex_type):
    graph.vertices[vertex_id].type = vertex_type


def test_dead_end_spur_off_a_loop():
    # Loop 0-1-2-3-0 with a two-vertex spur 2-4-5.
    graph = build_graph(6, [(0, 1), (1, 2), (2, 3), (3, 0), (2, 4), (4, 5)])
    mark(graph, 0, VertexType.FINISH)

    assert dead_ends(graph, 0) == [4, 5]


def test_one_way_trap_is_a_dead_end():
    graph = build_graph(4, [(0, 1), (1, 2), (2, 0), (1, 3)], directed=True)
    mark(graph, 0, VertexType.FINISH)

    assert dead_ends(graph, 0) == [3]


def test_checkpoints_are_never_reported_as_dead_ends():
    graph = build_graph(4, [(0, 1), (1, 2), (2, 0), (2, 3)])
    mark(graph, 0, VertexType.FINISH)
    mark(graph, 3, VertexType.CHECKPOINT)

    assert dead_ends(graph, 0) == []


def test_tiny_track_dead_end_and_cycle():
    track = load_track(TINY_TRACK)

    assert dead_ends(track.graph, 0) == [4]
    assert find_cycle(track.graph) is not None
    assert bridges(track.graph) == [5]


def test_bounded_paths_respect_caps():
    graph = build_graph(4, [(0, 1), (1, 3), (0, 2), (2, 3), (0, 3)])

    assert len(bounded_simple_paths(graph, 0, 3)) == 3
    assert len(bounded_simple_paths(graph, 0, 3, max_paths=2)) == 2
    assert bounded_simple_paths(graph, 0, 3, max_len=1) == [[4]]
    assert bounded_simple_paths(graph, 2, 2) == [[]]


def test_step_budget_stops_the_path_search_early():
    graph = build_graph(4, [(0, 1), (1, 3), (0, 2), (2, 3), (0, 3)])
    counters = Counters()

    paths = bounded_simple_paths(graph, 0, 3, max_steps=2, counters=counters)

    assert counters.counts["edges_examined"] == 2
    assert len(paths) < 3
    assert bounded_simple_paths(graph, 0, 3, max_steps=1000) == bounded_simple_paths(graph, 0, 3)


def test_step_budget_keeps_the_city_worst_pair_fast():
    track = load_track(TRACKS / "circuit_city.json")
    counters = Counters()

    bounded_simple_paths(track.graph, 5, 31, max_paths=4, max_steps=10_000, counters=counters)

    assert counters.counts["edges_examined"] <= 10_000


def test_counters_and_tracer_record_steps():
    graph = build_graph(3, [(0, 1), (1, 2)])
    counters = Counters()
    tracer = Tracer()

    bfs(graph, 0, counters=counters, tracer=tracer)

    assert counters.get("visit") == 3
    assert counters.get("enqueue") == 3
    assert counters.get("edges_examined") == 4
    assert tracer.steps[-1].kind == "visit"


graph_shapes = st.tuples(
    st.integers(0, 10_000), st.integers(1, 9), st.integers(0, 16), st.booleans()
)


@settings(max_examples=150, deadline=None)
@given(graph_shapes)
def test_bfs_matches_unit_weight_oracle(shape):
    seed, vertex_count, edge_count, directed = shape
    graph = random_graph(random.Random(seed), vertex_count, edge_count, directed)

    assert bfs(graph, 0).dist_edges == unit_distances(graph, 0)


@settings(max_examples=150, deadline=None)
@given(graph_shapes)
def test_components_and_bridges_match_union_find(shape):
    seed, vertex_count, edge_count, directed = shape
    graph = random_graph(random.Random(seed), vertex_count, edge_count, directed)
    whole = weak_component_count(graph)

    assert len(components(graph)) == whole

    expected = []
    for edge_id in graph.edges:
        if weak_component_count(graph, skip_edge=edge_id) > whole:
            expected.append(edge_id)

    assert sorted(bridges(graph)) == expected


def brute_force_paths(graph, s, t, max_len):
    found = set()

    for length in range(1, max_len + 1):
        for edge_ids in itertools.product(list(graph.edges), repeat=length):
            vertices = walk(graph, s, edge_ids)
            if vertices and vertices[-1] == t and len(set(vertices)) == len(vertices):
                found.add(edge_ids)

    return found


def walk(graph, start, edge_ids):
    vertices = [start]

    for edge_id in edge_ids:
        edge = graph.edges[edge_id]
        here = vertices[-1]
        if edge.u == here:
            vertices.append(edge.v)
        elif edge.v == here and not edge.directed:
            vertices.append(edge.u)
        else:
            return None

    return vertices


@settings(max_examples=60, deadline=None)
@given(st.integers(0, 10_000), st.integers(2, 5), st.integers(0, 6), st.booleans())
def test_bounded_paths_match_brute_force(seed, vertex_count, edge_count, directed):
    graph = random_graph(random.Random(seed), vertex_count, edge_count, directed)
    paths = bounded_simple_paths(graph, 0, 1, max_paths=1000, max_len=4)

    as_tuples = {tuple(path) for path in paths}
    assert len(as_tuples) == len(paths)
    assert as_tuples == brute_force_paths(graph, 0, 1, 4)


def has_directed_cycle(graph):
    indegree = {vertex_id: 0 for vertex_id in graph.vertices}
    for edge in graph.edges.values():
        indegree[edge.v] += 1

    ready = [vertex_id for vertex_id, count in indegree.items() if count == 0]
    removed = 0
    while ready:
        vertex = ready.pop()
        removed += 1
        for _edge, other in graph.neighbors(vertex):
            indegree[other] -= 1
            if indegree[other] == 0:
                ready.append(other)

    return removed < graph.vertex_count()


@settings(max_examples=150, deadline=None)
@given(graph_shapes)
def test_find_cycle_matches_oracle_and_is_closed(shape):
    seed, vertex_count, edge_count, directed = shape
    graph = random_graph(random.Random(seed), vertex_count, edge_count, directed)
    cycle = find_cycle(graph)

    if directed:
        expected = has_directed_cycle(graph)
    else:
        expected = graph.edge_count() > vertex_count - weak_component_count(graph)

    assert (cycle is not None) == expected
    if cycle is not None:
        assert is_closed_walk(graph, cycle)


def is_closed_walk(graph, cycle):
    first = graph.edges[cycle[0]]

    for start in (first.u, first.v):
        vertices = walk(graph, start, cycle)
        if vertices and vertices[-1] == vertices[0]:
            return True

    return False
