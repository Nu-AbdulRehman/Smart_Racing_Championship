import pytest

from srace.core.rules import load_rules
from srace.core.track_io import load_track
from srace.ui.lab import data_replay, graph_replay
from srace.ui.lab.inputs import build_inputs
from srace.ui.lab.runs import ALGORITHMS, run_algorithm
from srace.ui.theme import PROJECT_ROOT, load_ui_config

CIRCUITS = ("city", "harbor", "mountain")


@pytest.fixture(scope="module", params=CIRCUITS)
def inputs(request):
    track = load_track(PROJECT_ROOT / "data" / "tracks" / f"circuit_{request.param}.json")
    return build_inputs(track, 7, load_rules(), load_ui_config()["lab"])


def final(run, replay):
    return replay(run, len(run.steps))


@pytest.mark.parametrize("key", list(ALGORITHMS))
def test_every_algorithm_produces_a_trace(inputs, key):
    for run in run_algorithm(key, inputs):
        assert run.steps


def test_sort_replays_end_at_the_real_result(inputs):
    for key, replay in (
        ("merge_sort", data_replay.merge_state),
        ("quick_sort", data_replay.quick_state),
    ):
        run = run_algorithm(key, inputs)[0]
        assert final(run, replay).values == run.result


def test_heap_replays_pop_in_the_real_order(inputs):
    heap_sort = run_algorithm("heap_sort", inputs)[0]
    assert final(heap_sort, data_replay.heap_state).output == heap_sort.result

    heap = run_algorithm("heap", inputs)[0]
    assert final(heap, data_replay.heap_state).output == heap.result

    # Replaced records are popped too; the final drain is the last k pops.
    top_k = run_algorithm("top_k", inputs)[0]
    drained = final(top_k, data_replay.heap_state).output[-inputs.top_k :]
    assert drained[::-1] == top_k.result


def test_heap_replay_matches_heap_property_after_every_pop(inputs):
    run = run_algorithm("heap", inputs)[0]

    for index, step in enumerate(run.steps):
        if step.kind == "heap_pop":
            values = data_replay.heap_state(run, index + 1).values
            for child in range(1, len(values)):
                assert values[(child - 1) // 2] <= values[child]


def test_search_replay_settles_vertices_and_shows_path(inputs):
    for key in ("dijkstra", "astar"):
        run = run_algorithm(key, inputs)[0]
        state = final(run, lambda r, i: graph_replay.graph_state(r, i, 4))

        assert state.path_edges == run.result.path_edges
        assert graph_replay.FINALIZED in state.vertex_state.values()


def test_bfs_replay_labels_depths(inputs):
    run = run_algorithm("bfs", inputs)[0]
    state = graph_replay.graph_state(run, len(run.steps), 4)

    for vertex, depth in run.result.dist_edges.items():
        assert state.labels[vertex] == str(depth)


def test_prim_replay_accepts_tree_edges(inputs):
    run = run_algorithm("prim", inputs)[0]
    state = graph_replay.graph_state(run, len(run.steps), 4)

    assert sorted(state.tree_edges) == sorted(edge.id for edge in run.result)


def test_flashes_only_keep_recent_steps(inputs):
    run = run_algorithm("dijkstra", inputs)[0]
    state = graph_replay.graph_state(run, len(run.steps), 0)

    assert state.flash_edges == []


def test_dp_table_replay_matches_table(inputs):
    run = run_algorithm("dp_knapsack", inputs)[0]
    state = final(run, data_replay.table_state)
    table = run.result[2]

    for (row, col), value in state.cells.items():
        assert table[row][col] == value


def test_greedy_replay_takes_the_real_picks(inputs):
    run = run_algorithm("greedy", inputs)[0]
    state = final(run, data_replay.greedy_state)

    assert sorted(state.taken) == sorted(run.result[1])


def test_quick_sort_pivot_marker_points_at_the_pivot(inputs):
    run = run_algorithm("quick_sort", inputs)[0]

    for index, step in enumerate(run.steps):
        if step.kind == "pivot":
            state = data_replay.quick_state(run, index + 1)
            assert state.pivot == step.payload["low"]
