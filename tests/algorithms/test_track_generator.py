import math

from srace.algorithms.track_generator import generate_track
from srace.algorithms.track_validator import validate_track
from srace.core.track_io import track_from_dict, track_to_dict
from tests.algorithms.generator_inputs import LIMITS, PRESETS, RULES, generator_inputs

INPUTS = generator_inputs()


def test_fifty_seeds_give_valid_tracks_or_documented_rejections():
    valid = 0

    for seed in range(50):
        result = generate_track(seed, INPUTS)

        for attempt in result.rejected():
            assert attempt.report.reasons

        if result.track is not None:
            valid += 1
            assert validate_track(result.track, LIMITS, RULES.fuel, presets=PRESETS).ok

    assert valid >= 45


def test_some_attempt_is_rejected_with_a_reason():
    rejected = []

    for seed in range(10):
        rejected.extend(generate_track(seed, INPUTS).rejected())

    assert rejected
    assert rejected[0].report.reasons[0]


def test_same_seed_gives_identical_track():
    first = track_to_dict(generate_track(11, INPUTS).track)
    second = track_to_dict(generate_track(11, INPUTS).track)

    assert first == second


def test_generated_track_survives_the_loader_checks():
    track = generate_track(3, INPUTS).track
    again = track_from_dict(track_to_dict(track))

    for edge in again.graph.edges.values():
        start = again.graph.vertices[edge.u]
        end = again.graph.vertices[edge.v]
        assert edge.distance >= math.hypot(end.x - start.x, end.y - start.y)


def test_main_route_drives_the_whole_lap():
    track = generate_track(5, INPUTS).track
    here = track.start_vertex
    visited = [here]

    for edge_id in track.opponent_routes["main"]:
        edge = track.graph.edges[edge_id]
        assert here == edge.u or (here == edge.v and not edge.directed)
        here = edge.other(here)
        visited.append(here)

    assert here == track.lap_boundary_vertex
    position = 0
    for vertex_id in visited:
        if position < len(track.checkpoint_sequence):
            if vertex_id == track.checkpoint_sequence[position]:
                position += 1
    assert position == len(track.checkpoint_sequence)
