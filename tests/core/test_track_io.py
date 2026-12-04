import copy
import json
from pathlib import Path

import pytest

from srace.core.graph import VertexType
from srace.core.track_io import TrackFormatError, load_track, save_track, track_from_dict

TINY_TRACK = Path(__file__).resolve().parents[1] / "data" / "tiny_track.json"


def tiny_raw() -> dict:
    return json.loads(TINY_TRACK.read_text(encoding="utf-8"))


def test_tiny_track_loads():
    track = load_track(TINY_TRACK)

    assert track.name == "Tiny Loop"
    assert track.graph.vertex_count() == 5
    assert track.graph.edge_count() == 6
    assert track.checkpoint_sequence == [1, 2]
    assert track.graph.vertices[4].type == VertexType.DEAD_END


def test_fuel_costs_are_rounded_to_whole_units():
    track = load_track(TINY_TRACK)

    assert track.graph.edges[1].fuel_cost == 3
    assert track.graph.edges[2].fuel_cost == 3
    assert isinstance(track.graph.edges[0].fuel_cost, int)


def test_optional_fields_are_read():
    track = load_track(TINY_TRACK)
    shortcut = track.graph.edges[4]

    assert shortcut.is_shortcut and shortcut.directed
    assert shortcut.obstacle_penalty == 0.3
    assert track.graph.edges[1].polyline[1] == (110.0, 50.0)


def test_save_then_load_round_trips(tmp_path: Path):
    track = load_track(TINY_TRACK)
    out_path = tmp_path / "copy.json"

    save_track(track, out_path)
    again = load_track(out_path)

    assert again.graph.edges[4].distance == track.graph.edges[4].distance
    assert again.reference == track.reference
    assert len(again.graph.adj[0]) == len(track.graph.adj[0])


def test_missing_field_is_reported():
    raw = tiny_raw()
    del raw["edges"][0]["distance"]

    with pytest.raises(TrackFormatError, match="distance"):
        track_from_dict(raw)


def test_wrong_type_is_reported():
    raw = tiny_raw()
    raw["laps"] = "three"

    with pytest.raises(TrackFormatError, match="laps"):
        track_from_dict(raw)


def test_road_shorter_than_straight_line_is_rejected():
    raw = tiny_raw()
    raw["edges"][4]["distance"] = 100

    with pytest.raises(TrackFormatError, match="straight line"):
        track_from_dict(raw)


def test_unknown_vertex_reference_is_rejected():
    bad_edge = copy.deepcopy(tiny_raw())
    bad_edge["edges"][0]["v"] = 99

    with pytest.raises(TrackFormatError):
        track_from_dict(bad_edge)

    bad_checkpoint = tiny_raw()
    bad_checkpoint["checkpoint_sequence"].append(99)

    with pytest.raises(TrackFormatError, match="99"):
        track_from_dict(bad_checkpoint)


def test_unknown_vertex_type_is_rejected():
    raw = tiny_raw()
    raw["vertices"][0]["type"] = "spaceport"

    with pytest.raises(TrackFormatError, match="spaceport"):
        track_from_dict(raw)
