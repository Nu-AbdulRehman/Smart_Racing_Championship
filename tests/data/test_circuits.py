import json
from pathlib import Path

import pytest

from srace.algorithms.routing import RouteRequest, plan_route
from srace.algorithms.track_validator import validate_track
from srace.core.cost import load_presets, reference_from_dict
from srace.core.track_io import load_track
from srace.engine.headless import run_race
from tests.algorithms.generator_inputs import LIMITS, RULES

TRACKS = Path(__file__).resolve().parents[2] / "data" / "tracks"
HAND_MADE = ["circuit_harbor.json", "circuit_mountain.json", "circuit_city.json"]
BOOK = load_presets()


@pytest.mark.parametrize("file_name", HAND_MADE + ["circuit_generated.json"])
def test_circuit_passes_the_validator(file_name):
    report = validate_track(load_track(TRACKS / file_name), LIMITS, RULES.fuel, presets=BOOK)

    assert report.ok, report.reasons


def lap_plan(track, preset: str) -> list[int]:
    model = BOOK.model(preset, reference_from_dict(track.reference), RULES.fuel.difficulty_factor)
    request = RouteRequest(track.start_vertex, track.checkpoint_sequence, track.start_vertex)

    return plan_route(track.graph, request, model).route_edges()


def test_city_speed_and_safety_choose_different_routes():
    track = load_track(TRACKS / "circuit_city.json")

    assert lap_plan(track, "speed") != lap_plan(track, "safety")


def drive(track, start: int, edge_ids: list[int]) -> list[int]:
    here = start
    visited = [here]

    for edge_id in edge_ids:
        edge = track.graph.edges[edge_id]
        assert here == edge.u or (here == edge.v and not edge.directed)
        here = edge.other(here)
        visited.append(here)

    return visited


@pytest.mark.parametrize("file_name", HAND_MADE)
def test_main_route_and_detours_are_drivable(file_name):
    track = load_track(TRACKS / file_name)
    visited = drive(track, track.start_vertex, track.opponent_routes["main"])

    assert visited[-1] == track.lap_boundary_vertex
    position = 0
    for vertex_id in visited:
        if position < len(track.checkpoint_sequence):
            if vertex_id == track.checkpoint_sequence[position]:
                position += 1
    assert position == len(track.checkpoint_sequence)

    for blocked, detour in track.opponent_routes["detours"].items():
        assert int(blocked) not in detour
        assert detour


def first_entries(track) -> dict[int, int]:
    """The vertex where the main route first enters each of its edges."""
    entries = {}
    here = track.start_vertex

    for edge_id in track.opponent_routes["main"]:
        entries.setdefault(edge_id, here)
        here = track.graph.edges[edge_id].other(here)

    return entries


@pytest.mark.parametrize("file_name", HAND_MADE)
def test_each_detour_joins_the_ends_of_its_blocked_road(file_name):
    track = load_track(TRACKS / file_name)
    entries = first_entries(track)

    for blocked, detour in track.opponent_routes["detours"].items():
        start = entries[int(blocked)]
        end = track.graph.edges[int(blocked)].other(start)

        assert drive(track, start, detour)[-1] == end


@pytest.mark.parametrize("file_name", HAND_MADE + ["circuit_generated.json"])
def test_event_script_targets_exist_and_kinds_match_rules(file_name):
    track = load_track(TRACKS / file_name)
    vertex_kinds = ("nitro_booster", "station_availability")

    for item in track.event_script:
        assert item["kind"] in RULES.events
        targets = track.graph.vertices if item["kind"] in vertex_kinds else track.graph.edges
        assert item["target"] in targets


def test_committed_files_match_the_author_script(tmp_path, monkeypatch):
    import sys

    tools_dir = str(Path(__file__).resolve().parents[2] / "tools")
    monkeypatch.syspath_prepend(tools_dir)
    sys.modules.pop("author_tracks", None)
    import author_tracks

    monkeypatch.setattr(author_tracks, "TRACKS_DIR", tmp_path)
    monkeypatch.setattr(sys, "argv", ["author_tracks.py"])
    author_tracks.main()

    for file_name in HAND_MADE:
        fresh = json.loads((tmp_path / file_name).read_text(encoding="utf-8"))
        committed = json.loads((TRACKS / file_name).read_text(encoding="utf-8"))
        assert fresh == committed


@pytest.mark.parametrize("file_name", HAND_MADE + ["circuit_generated.json"])
def test_every_car_finishes_before_the_hard_time_cap(file_name):
    engine = run_race(load_track(TRACKS / file_name), RULES)
    leader_time = engine.results[0].finish_time

    # The cap ends a race that nobody has finished, so the leader must beat it.
    assert leader_time is not None and leader_time < RULES.race.hard_time_cap
    for result in engine.results:
        assert result.laps_done == RULES.race.laps
