from pathlib import Path

from srace.algorithms.track_generator import generate_track
from srace.algorithms.track_validator import fuel_units, lap_legs, validate_track
from srace.core.graph import EdgeStatus
from srace.core.track_io import load_track
from tests.algorithms.generator_inputs import LIMITS, RULES, generator_inputs

TINY_TRACK = Path(__file__).resolve().parents[1] / "data" / "tiny_track.json"


def valid_track():
    return generate_track(7, generator_inputs()).track


def test_generated_track_passes():
    report = validate_track(valid_track(), LIMITS, RULES.fuel)

    assert report.ok, report.reasons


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
