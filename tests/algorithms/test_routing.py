from pathlib import Path

from srace.algorithms.routing import (
    RouteRequest,
    compare_routes,
    leg_targets,
    needs_replan,
    plan_route,
)
from srace.core.cost import load_presets, reference_from_dict
from srace.core.graph import EdgeStatus
from srace.core.track_io import load_track

TINY_TRACK = Path(__file__).resolve().parents[1] / "data" / "tiny_track.json"
BOOK = load_presets()


def tiny_setup(preset: str = "balanced"):
    track = load_track(TINY_TRACK)
    model = BOOK.model(preset, reference_from_dict(track.reference), 0.1)

    return track, model


def full_request(track, laps: int) -> RouteRequest:
    return RouteRequest(
        track.start_vertex, track.checkpoint_sequence, track.lap_boundary_vertex, 0, laps
    )


def visited_vertices(graph, start, route_edges):
    vertices = [start]

    for edge_id in route_edges:
        vertices.append(graph.edges[edge_id].other(vertices[-1]))

    return vertices


def is_subsequence(needed, vertices):
    position = 0

    for vertex in vertices:
        if position < len(needed) and vertex == needed[position]:
            position += 1

    return position == len(needed)


def test_leg_targets_cover_the_rest_of_the_lap_then_whole_laps():
    request = RouteRequest(1, [1, 2], 0, next_checkpoint_index=1, laps_remaining=2)

    assert leg_targets(request) == [2, 0, 1, 2, 0]
    assert leg_targets(RouteRequest(0, [1, 2], 0, 0, 0)) == []


def test_plan_visits_every_checkpoint_in_order_each_lap():
    track, model = tiny_setup()
    plan = plan_route(track.graph, full_request(track, 2), model)

    assert plan.is_feasible
    vertices = visited_vertices(track.graph, track.start_vertex, plan.route_edges())
    assert is_subsequence([1, 2, 0, 1, 2, 0], vertices)
    assert (
        plan.breakdown.total == plan.total_cost
        or abs(plan.breakdown.total - plan.total_cost) < 1e-9
    )


def test_dijkstra_and_astar_plans_cost_the_same():
    track, model = tiny_setup("speed")
    request = full_request(track, 3)

    guided = plan_route(track.graph, request, model)
    plain = plan_route(track.graph, request, model, use_astar=False)

    assert abs(guided.total_cost - plain.total_cost) < 1e-9


def test_closing_a_road_mid_race_replans_around_it():
    track, model = tiny_setup()
    request = RouteRequest(1, track.checkpoint_sequence, 0, 1, 1)
    before = plan_route(track.graph, request, model)
    assert before.route_edges()[0] == 1

    track.graph.set_edge_status(1, EdgeStatus.BLOCKED)
    assert needs_replan(before.route_edges(), [1])

    after = plan_route(track.graph, request, model)
    assert after.is_feasible
    assert 1 not in after.route_edges()


def test_unreachable_checkpoint_is_reported_not_raised():
    track, model = tiny_setup()
    track.graph.set_edge_status(1, EdgeStatus.BLOCKED)
    track.graph.set_edge_status(4, EdgeStatus.BLOCKED)
    track.graph.set_edge_status(2, EdgeStatus.BLOCKED)

    plan = plan_route(track.graph, RouteRequest(1, [1, 2], 0, 1, 1), model)

    assert not plan.is_feasible
    assert "vertex 2" in plan.reason


def test_compare_routes_merges_equal_optima_and_adds_an_alternative():
    track, _model = tiny_setup()
    reference = reference_from_dict(track.reference)
    presets = {}
    for name in BOOK.presets:
        presets[name] = BOOK.model(name, reference, 0.1)

    options = compare_routes(track.graph, 0, 2, presets)
    labels = []
    for option in options:
        labels.extend(option.labels)
        assert set(option.breakdowns) == set(presets)

    assert set(BOOK.presets) <= set(labels)
    assert "alternative" in labels
    assert len({tuple(option.path_edges) for option in options}) == len(options)


def test_compare_routes_step_budget_bounds_the_alternative_search():
    track = load_track(
        Path(__file__).resolve().parents[2] / "data" / "tracks" / "circuit_city.json"
    )
    reference = reference_from_dict(track.reference)
    presets = {"balanced": BOOK.model("balanced", reference, 0.1)}

    options = compare_routes(track.graph, 5, 31, presets, max_steps=10_000)

    assert options[0].labels == ["balanced"]
