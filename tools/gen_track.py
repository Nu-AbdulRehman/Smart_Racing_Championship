"""Generates a circuit from a seed and saves it, plus the first rejected candidate and why.
Usage: python tools/gen_track.py --seed 7 [--out data/tracks/circuit_generated.json]"""

import argparse
import json
from pathlib import Path

from author_tracks import detours
from circuits import event

from srace.algorithms.track_generator import (
    GenerationResult,
    GeneratorInputs,
    generate_track,
    load_generator_settings,
)
from srace.algorithms.track_validator import load_limits
from srace.core.cost import load_presets
from srace.core.graph import VertexType
from srace.core.rules import load_rules
from srace.core.track_io import Track, save_track, track_to_dict

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "tracks" / "circuit_generated.json"
DEFAULT_REJECTED = ROOT / "data" / "tracks" / "rejected_candidate.json"


def build_inputs() -> GeneratorInputs:
    rules = load_rules()
    settings = load_generator_settings()
    presets = load_presets()

    return GeneratorInputs(
        settings, load_limits(), rules.fuel, presets.terms, rules.race.laps, presets=presets
    )


def event_roads(track: Track, route_detours: dict) -> list[int]:
    """Plain roads on the main route that have a way round, in route order, each once."""
    roads = []

    for edge_id in track.opponent_routes["main"]:
        is_plain = not track.graph.edges[edge_id].is_shortcut
        if is_plain and str(edge_id) in route_detours and edge_id not in roads:
            roads.append(edge_id)

    return roads


def first_shortcut(track: Track) -> int:
    for edge_id in sorted(track.graph.edges):
        if track.graph.edges[edge_id].is_shortcut:
            return edge_id

    raise ValueError("the circuit has no shortcut")


def first_station(track: Track) -> int:
    for vertex_id in sorted(track.graph.vertices):
        if track.graph.vertices[vertex_id].type == VertexType.FUEL_STATION:
            return vertex_id

    raise ValueError("the circuit has no fuel station")


def add_race_events(track: Track, times: dict) -> None:
    """Adds detours for Opponent 1 and a fixed event script, spread over the main route.
    Times come from config/generator.json; the speed cap is the rules' default."""
    start = track.start_vertex
    route_detours = detours(track.graph, start, track.opponent_routes["main"])
    track.opponent_routes["detours"] = route_detours

    roads = event_roads(track, route_detours)
    blocked = roads[len(roads) // 4]
    oily = roads[len(roads) // 2]
    slow = roads[3 * len(roads) // 4]
    shortcut = first_shortcut(track)

    track.event_script = [
        event(times["blockage_start"], "road_blockage", blocked, "start"),
        event(times["blockage_end"], "road_blockage", blocked, "end"),
        event(times["shortcut_close"], "shortcut_toggle", shortcut, "close"),
        event(times["shortcut_open"], "shortcut_toggle", shortcut, "open"),
        event(times["oil_spill"], "oil_spill", oily, "start"),
        event(times["speed_restriction"], "speed_restriction", slow, "start"),
        event(times["station_off"], "station_availability", first_station(track), "off"),
    ]


def save_first_rejection(result: GenerationResult, path: Path) -> bool:
    """Saves the first rejected candidate that got far enough to have a layout."""
    for attempt in result.rejected():
        if attempt.track is None:
            continue

        raw = track_to_dict(attempt.track)
        raw["rejection_reasons"] = list(attempt.report.reasons)
        path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
        return True

    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a circuit from a seed.")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--rejected-out", type=Path, default=DEFAULT_REJECTED)
    args = parser.parse_args()

    result = generate_track(args.seed, build_inputs())
    for attempt in result.rejected():
        print(f"attempt {attempt.number} rejected: {'; '.join(attempt.report.reasons)}")

    if save_first_rejection(result, args.rejected_out):
        print(f"rejected candidate saved to {args.rejected_out}")

    if result.track is None:
        print(f"no valid circuit for seed {args.seed}")
        return

    add_race_events(result.track, load_generator_settings()["event_times"])
    save_track(result.track, args.out)
    print(f"valid circuit after {len(result.attempts)} attempts saved to {args.out}")


if __name__ == "__main__":
    main()
