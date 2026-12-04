from dataclasses import replace
from pathlib import Path

from srace.algorithms.track_generator import generate_track
from srace.algorithms.track_validator import (
    estimated_race_time,
    fuel_units,
    lap_legs,
    validate_track,
)
from srace.core.cost import load_presets
from srace.core.graph import Edge, EdgeStatus, Graph, Vertex, VertexType
from srace.core.track_io import Track, load_track
from tests.algorithms.generator_inputs import LIMITS, RULES, generator_inputs

TINY_TRACK = Path(__file__).resolve().parents[1] / "data" / "tiny_track.json"


def valid_track():
    return generate_track(7, generator_inputs()).track


def test_generated_track_passes():
    report = validate_track(valid_track(), LIMITS, RULES.fuel)

    assert report.ok, report.reasons


def test_alternative_route_search_stops_at_its_step_budget():
    starved = replace(LIMITS, alternative_search_steps=1)

    report = validate_track(valid_track(), starved, RULES.fuel)

    assert "no leg has 2 alternative routes" in report.reasons


def test_tiny_track_lists_every_missing_minimum():
    report = validate_track(load_track(TINY_TRACK), LIMITS, RULES.fuel)

    assert not report.ok
    assert "only 2 checkpoints, need at least 10" in report.reasons
    assert "only 1 shortcuts, need at least 2" in report.reasons
    assert "only 0 nitro pickups, need at least 1" in report.reasons


def test_crafted_bad_candidate_is_rejected_for_checkpoint_order():
    track = valid_track()
    first_checkpoint = track.checkpoint_sequence[0]

    for edge, _other in list(track.graph.predecessors(first_checkpoint)):
        track.graph.set_edge_status(edge.id, EdgeStatus.BLOCKED)

    report = validate_track(track, LIMITS, RULES.fuel)

    assert not report.ok
    assert any(f"vertex {first_checkpoint} unreachable" in reason for reason in report.reasons)


def test_empty_tank_rules_make_refuel_infeasible():
    track = valid_track()
    for vertex in track.graph.vertices.values():
        vertex.active = False

    report = validate_track(track, LIMITS, RULES.fuel)

    assert any(reason.startswith("no feasible refuel plan") for reason in report.reasons)


def test_lap_legs_include_the_lap_return():
    track = load_track(TINY_TRACK)

    assert lap_legs(track) == [(0, 1), (1, 2), (2, 0), (0, 1)]


def test_fuel_units_round_up_with_difficulty():
    track = load_track(TINY_TRACK)

    assert fuel_units(track.graph.edges[0], RULES.fuel) == 3
    assert fuel_units(track.graph.edges[2], RULES.fuel) == 4


def detour_or_dry_road_track() -> Track:
    """S-F-C passes fuel station F; the direct S-C road is quicker but has no station.
    Two trips on the direct road burn 120 fuel, more than one full tank."""
    graph = Graph()
    graph.add_vertex(Vertex(0, 0.0, 0.0, VertexType.START))
    graph.add_vertex(Vertex(1, 100.0, 50.0, VertexType.FUEL_STATION))
    graph.add_vertex(Vertex(2, 200.0, 0.0, VertexType.CHECKPOINT, checkpoint_order=0))

    graph.add_edge(Edge(0, 0, 1, 120.0, 20.0, 30))
    graph.add_edge(Edge(1, 1, 2, 120.0, 20.0, 30))
    graph.add_edge(Edge(2, 0, 2, 250.0, 5.0, 60))

    return Track("Dry road", 0, graph, 1, 0, 0, [2])


def test_preset_route_that_runs_dry_is_rejected():
    track = detour_or_dry_road_track()

    report = validate_track(track, LIMITS, RULES.fuel, presets=load_presets())

    assert any(
        reason.startswith("no feasible refuel plan on the speed route") for reason in report.reasons
    )


def test_without_presets_only_the_shortest_distance_route_is_checked():
    report = validate_track(detour_or_dry_road_track(), LIMITS, RULES.fuel)

    assert not any("refuel" in reason for reason in report.reasons)


def test_race_time_estimate_drives_the_quickest_legal_lap():
    track = load_track(TINY_TRACK)

    # Each lap: 0-1 (10 s), 1-2 (11 s), then 2-3-0 (20 s), since the one-way shortcut
    # only runs 0 to 2. A full tank covers both laps, so there are no stops.
    assert estimated_race_time(track, RULES.fuel) == 2 * (10 + 11 + 20)


def test_generated_track_fits_the_race_time_limit():
    estimate = estimated_race_time(valid_track(), RULES.fuel)

    assert estimate is not None and estimate <= LIMITS.max_race_seconds


def test_track_over_the_race_time_limit_is_rejected():
    track = valid_track()
    estimate = estimated_race_time(track, RULES.fuel)
    tight = replace(LIMITS, max_race_seconds=estimate - 1.0)

    report = validate_track(track, tight, RULES.fuel)

    assert not report.ok
    assert f"estimated race time {estimate:.0f} s, over the {estimate - 1.0:.0f} s limit" in (
        report.reasons
    )


def test_race_time_limit_leaves_room_under_the_hard_cap():
    assert LIMITS.max_race_seconds < RULES.race.hard_time_cap
