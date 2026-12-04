"""Run a whole race with no window: for tests, replays and `main.py --headless`.
Every racer gets a route-following driver until the opponent strategies take over."""

from srace.core.cost import CostWeights, PresetBook, load_presets, reference_from_dict
from srace.core.models import Racer
from srace.core.rules import Rules
from srace.core.track_io import Track
from srace.engine.autopilot import RouteFollower
from srace.engine.bus import EventBus
from srace.engine.driver import Driver
from srace.engine.race import RaceEngine

RACER_PRESETS = ("balanced", "speed", "economy", "safety")


# Shortest distance: the route the track validator proves can be refuelled.
DISTANCE_ONLY = CostWeights(distance=1.0, time=0.0, fuel=0.0, risk=0.0, obstacle=0.0)


def preset_driver(track: Track, rules: Rules, book: PresetBook, preset: str) -> RouteFollower:
    reference = reference_from_dict(track.reference)
    factor = rules.fuel.difficulty_factor

    model = book.model(preset, reference, factor)
    fallback = book.custom(DISTANCE_ONLY, reference, factor)

    return RouteFollower(model, fallback)


def default_entrants(track: Track, rules: Rules) -> list[tuple[Racer, Driver]]:
    """Racer 0 is the player on Balanced; racers 1-3 drive the other presets."""
    book = load_presets()
    entrants = []

    for racer_id, preset in enumerate(RACER_PRESETS):
        is_player = racer_id == 0
        name = "Player" if is_player else f"Opponent {racer_id}"

        racer = Racer(racer_id, name, is_player=is_player)
        entrants.append((racer, preset_driver(track, rules, book, preset)))

    return entrants


def run_race(
    track: Track,
    rules: Rules,
    entrants: list[tuple[Racer, Driver]] | None = None,
    bus: EventBus | None = None,
) -> RaceEngine:
    """Step the race at the fixed tick rate until it ends; the time limit always ends it."""
    if entrants is None:
        entrants = default_entrants(track, rules)

    engine = RaceEngine(rules, track, entrants, bus)
    while not engine.is_finished:
        engine.step(engine.fixed_dt)

    return engine
