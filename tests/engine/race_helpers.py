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


def tiny_track(event_script: list[dict] | None = None) -> Track:
    raw = json.loads(TINY_TRACK.read_text(encoding="utf-8"))
    raw["event_script"] = event_script or []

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
