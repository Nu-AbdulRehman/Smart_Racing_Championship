"""Tracks and drivers for race engine tests."""

import json
from pathlib import Path

from srace.core.models import Racer
from srace.core.rules import Rules, load_rules
from srace.core.track_io import Track, track_from_dict
from srace.engine.driver import Driver, RaceView
from srace.engine.headless import default_entrants
from srace.engine.race import RaceEngine

TINY_TRACK = Path(__file__).resolve().parents[1] / "data" / "tiny_track.json"
RULES = load_rules()


# Main lap 0-1-2-3-0; each detour goes round its road through the one-way shortcut 0->2.
TINY_ROUTES = {"main": [0, 1, 2, 3], "detours": {"0": [4, 1], "1": [0, 4]}}

# A legal one-way shortcut from checkpoint 2 to the lap line that skips the station.
STATION_BYPASS = {
    "id": 6, "u": 2, "v": 0, "distance": 150, "base_time": 13, "fuel_cost": 4,
    "difficulty": 2, "is_shortcut": True, "directed": True,
}  # fmt: skip


def tiny_track(event_script: list[dict] | None = None, has_bypass: bool = False) -> Track:
    raw = json.loads(TINY_TRACK.read_text(encoding="utf-8"))
    raw["event_script"] = event_script or []
    raw["opponent_routes"] = TINY_ROUTES

    if has_bypass:
        raw["edges"].append(STATION_BYPASS)

    return track_from_dict(raw)


class FixedRoute(Driver):
    """Drives a fixed list of edges, then waits."""

    def __init__(self, edge_ids: list[int], nitro: bool = False) -> None:
        self.route = list(edge_ids)
        self.nitro = nitro

    def choose_next_edge(self, race: RaceView, racer: Racer) -> int | None:
        if not self.route:
            return None

        return self.route[0]

    def on_arrival(self, race: RaceView, racer: Racer, edge_id: int) -> None:
        self.route.pop(0)

    def wants_nitro(self, race: RaceView, racer: Racer) -> bool:
        return self.nitro


def one_racer(track: Track, driver: Driver, rules: Rules = RULES) -> RaceEngine:
    return RaceEngine(rules, track, [(Racer(0, "Solo", is_player=True), driver)])


def refuel_vertices(engine: RaceEngine, racer_id: int = 0) -> list[str]:
    found = []

    for line in engine.log.lines:
        parts = line.split("|")
        if parts[1] == "REFUEL_START" and parts[2] == str(racer_id):
            found.append(parts[-1])

    return found


def full_field(track: Track, rules: Rules = RULES) -> RaceEngine:
    return RaceEngine(rules, track, default_entrants(track, rules))


def run(engine: RaceEngine, seconds: float | None = None) -> RaceEngine:
    ticks = 0
    limit = None if seconds is None else round(seconds * RULES.race.tick_rate)

    while not engine.is_finished and (limit is None or ticks < limit):
        engine.step(engine.fixed_dt)
        ticks += 1

    return engine


def labels(engine: RaceEngine, racer_id: int | None = 0) -> list[str]:
    wanted = "-" if racer_id is None else str(racer_id)
    found = []

    for line in engine.log.lines:
        parts = line.split("|")
        if parts[2] == wanted:
            found.append(parts[1])

    return found
