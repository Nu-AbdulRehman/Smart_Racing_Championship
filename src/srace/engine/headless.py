"""Run a whole race with no window: for tests, replays and `main.py --headless`.
Racer 0 is the player on autopilot; racers 1-3 are the three opponent strategies."""

from srace.core.cost import CostModel, PresetBook, load_presets, reference_from_dict
from srace.core.models import Racer
from srace.core.rules import Rules
from srace.core.track_io import Track
from srace.engine.autopilot import DISTANCE_ONLY, RouteFollower
from srace.engine.bus import EventBus
from srace.engine.driver import Driver
from srace.engine.opponents import FixedRouteAI, ShortcutAI, ShortestDistanceAI, stored_routes
from srace.engine.race import RaceEngine

PLAYER_PRESET = "balanced"


def distance_model(track: Track, rules: Rules, book: PresetBook) -> CostModel:
    reference = reference_from_dict(track.reference)
    return book.custom(DISTANCE_ONLY, reference, rules.fuel.difficulty_factor)


def preset_driver(track: Track, rules: Rules, book: PresetBook, preset: str) -> RouteFollower:
    reference = reference_from_dict(track.reference)
    model = book.model(preset, reference, rules.fuel.difficulty_factor)

    return RouteFollower(model, distance_model(track, rules, book))


def opponent_drivers(track: Track, rules: Rules, book: PresetBook) -> list[Driver]:
    """Opponents 1, 2 and 3 in order: stored route, shortcut taker, shortest distance."""
    main_route, detours = stored_routes(track)

    return [
        FixedRouteAI(main_route, detours),
        ShortcutAI(main_route, detours),
        ShortestDistanceAI(distance_model(track, rules, book)),
    ]


def default_entrants(
    track: Track, rules: Rules, player_driver: Driver | None = None
) -> list[tuple[Racer, Driver]]:
    """Racer 0 is the player (the Balanced autopilot unless a driver is given); 1-3 opponents."""
    book = load_presets()
    if player_driver is None:
        player_driver = preset_driver(track, rules, book, PLAYER_PRESET)

    entrants = [(Racer(0, "Player", is_player=True), player_driver)]

    for racer_id, driver in enumerate(opponent_drivers(track, rules, book), start=1):
        entrants.append((Racer(racer_id, f"Opponent {racer_id}"), driver))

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
