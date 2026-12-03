import json
import math
from functools import cmp_to_key

from experiments import gen_inputs
from srace.core.comparator import ChampionshipComparator


def is_connected(n: int, edges: list) -> bool:
    neighbours = {vertex: [] for vertex in range(n)}
    for u, v, _ in edges:
        neighbours[u].append(v)
        neighbours[v].append(u)

    seen = {0}
    stack = [0]
    while stack:
        for other in neighbours[stack.pop()]:
            if other not in seen:
                seen.add(other)
                stack.append(other)

    return len(seen) == n


def test_geometric_graph_is_seeded_connected_and_sized():
    graph = gen_inputs.geometric_graph(200, 4, seed=5)

    assert graph == gen_inputs.geometric_graph(200, 4, seed=5)
    assert len(graph["edges"]) == 400
    assert is_connected(200, graph["edges"])


def test_road_length_never_below_straight_line():
    graph = gen_inputs.geometric_graph(100, 8, seed=2)
    points = graph["points"]

    for u, v, distance in graph["edges"]:
        assert distance >= math.dist(points[u], points[v]) - 1e-3


def test_grid_graph_edge_count():
    graph = gen_inputs.grid_graph(5, 6, seed=1)

    assert len(graph["points"]) == 30
    assert len(graph["edges"]) == 5 * 5 + 4 * 6


def test_knapsack_items_are_positive_integers():
    items = gen_inputs.knapsack_items(20, 50, 30, seed=4)

    assert len(items) == 20
    for _item_id, cost, benefit in items:
        assert 1 <= cost <= 50 and 1 <= benefit <= 30


def test_tie_heavy_events_share_trigger_times():
    events = gen_inputs.race_events(500, 0.5, tie_heavy=True, seed=9)
    cancelled = [event for event in events if event["cancelled"]]

    assert len({event["trigger_time"] for event in events}) <= 5
    assert 150 < len(cancelled) < 350


def test_standing_kinds_have_expected_order():
    compare = ChampionshipComparator()

    for kind in gen_inputs.STANDING_KINDS:
        records = gen_inputs.standings(50, kind, seed=8)
        ranked = sorted(records, key=cmp_to_key(compare))

        if kind == "sorted":
            assert records == ranked
        if kind == "reverse":
            assert records == ranked[::-1]


def test_save_inputs_writes_json(tmp_path):
    records = gen_inputs.standings(3, "random", seed=1)

    path = gen_inputs.save_inputs(records, tmp_path / "inputs.json")

    assert json.loads(path.read_text(encoding="utf-8"))[0]["racer_id"] == 0
