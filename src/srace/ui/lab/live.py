"""Live inputs for the Algorithm Lab: the state of a race in progress and championship standings.
They replace the seeded fields of LabInputs; everything else stays as build_inputs made it."""

from dataclasses import replace
from typing import Any

from srace.core.models import ChampionshipEntry, Racer
from srace.core.rules import Rules
from srace.core.track_io import Track
from srace.engine.championship import Championship, projected_top_k
from srace.engine.headless import default_entrants
from srace.engine.progress import index_in_lap, next_target, positions
from srace.engine.race import RaceEngine
from srace.ui.lab.inputs import LabInputs, build_inputs, lap_route, refuel_route

SOURCES = ["seeded", "race", "standings"]
SOURCE_TITLES = {"seeded": "SEEDED DATA", "race": "LIVE RACE", "standings": "STANDINGS"}


def race_until(track: Track, rules: Rules, seconds: float) -> RaceEngine:
    """A headless race on the default field, stopped `seconds` into the race."""
    engine = RaceEngine(rules, track, default_entrants(track, rules))

    while not engine.is_finished and engine.time < seconds:
        engine.step(engine.fixed_dt)

    return engine


def player_of(engine: RaceEngine) -> Racer:
    for slot in engine.slots:
        if slot.racer.is_player:
            return slot.racer

    return engine.slots[0].racer


def rest_of_lap(racer: Racer, track: Track) -> list[int]:
    """The checkpoints still to pass this lap, then the lap line."""
    sequence = list(track.checkpoint_sequence)
    done = index_in_lap(racer, track)

    return sequence[done:] + [track.lap_boundary_vertex]


def with_race_state(inputs: LabInputs, engine: RaceEngine) -> LabInputs:
    """Routes from the player's vertex to their next target over the live graph, which already
    holds the race's closures and effects; refuel DP on the rest of the lap with live fuel."""
    track = engine.track
    player = player_of(engine)
    source = player.current_vertex

    lap_edges = lap_route(track, source, rest_of_lap(player, track))
    stops, leg_fuel = refuel_route(track, lap_edges, source)
    standings = live_standings(engine)

    return replace(
        inputs,
        track=track,
        source=source,
        target=next_target(player, track),
        lap_edges=lap_edges,
        stops=stops,
        leg_fuel=leg_fuel,
        start_fuel=player.fuel,
        records=standings,
        top_k=min(inputs.top_k, len(standings)),
    )


def live_standings(engine: RaceEngine) -> list[ChampionshipEntry]:
    """Projected championship standings at this moment: points for each current position."""
    racers = []
    for slot in engine.slots:
        racers.append(slot.racer)

    championship = Championship(engine.rules, racers)
    return projected_top_k(championship, positions(racers), len(racers))


def with_standings(inputs: LabInputs, entries: list[ChampionshipEntry]) -> LabInputs:
    return replace(inputs, records=list(entries), top_k=min(inputs.top_k, len(entries)))


def one_race_standings(track: Track, rules: Rules) -> list[ChampionshipEntry]:
    """Standings after one headless race, for when the Lab is opened without a championship."""
    engine = race_until(track, rules, float("inf"))

    racers = []
    for slot in engine.slots:
        racers.append(slot.racer)

    championship = Championship(rules, racers)
    championship.record_race(engine.results)
    return championship.entries


class LabData:
    """Which data the Lab runs on: seeded, a race in progress, or championship standings.
    A screen can pass its live race or championship; otherwise they are run headless."""

    def __init__(
        self,
        lab: dict[str, Any],
        rules: Rules,
        race: RaceEngine | None = None,
        championship: Championship | None = None,
    ) -> None:
        self.lab = lab
        self.rules = rules
        self.race = race
        self.championship = championship
        self.standings_cache: dict[str, list[ChampionshipEntry]] = {}

        self.source = "seeded"
        if race is not None:
            self.source = "race"
        elif championship is not None:
            self.source = "standings"

    @property
    def title(self) -> str:
        return SOURCE_TITLES[self.source]

    def next_source(self) -> None:
        self.source = SOURCES[(SOURCES.index(self.source) + 1) % len(SOURCES)]

    def inputs(self, track: Track, seed: int) -> LabInputs:
        inputs = build_inputs(track, seed, self.rules, self.lab)

        if self.source == "race":
            return with_race_state(inputs, self.race_for(track))

        if self.source == "standings":
            return with_standings(inputs, self.standings_for(track))

        return inputs

    def race_for(self, track: Track) -> RaceEngine:
        if self.race is not None:
            return self.race

        return race_until(track, self.rules, self.lab["race_state_seconds"])

    def standings_for(self, track: Track) -> list[ChampionshipEntry]:
        if self.championship is not None:
            return self.championship.entries

        # One headless race takes a few seconds, so each circuit runs it once.
        if track.name not in self.standings_cache:
            self.standings_cache[track.name] = one_race_standings(track, self.rules)

        return self.standings_cache[track.name]
