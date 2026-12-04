from dataclasses import replace

import pytest

from srace.core.cost import load_presets
from srace.core.graph import EdgeStatus
from srace.core.track_io import Track, load_track
from srace.engine.championship import TRACKS_DIR
from srace.engine.driver import Driver
from srace.engine.headless import distance_model
from srace.engine.opponents import FixedRouteAI, ShortcutAI, ShortestDistanceAI, stored_routes
from tests.engine.race_helpers import RULES, labels, one_racer, refuel_vertices, run, tiny_track

BLOCK_ROAD_1 = [{"time": 0.0, "kind": "road_blockage", "target": 1}]
STRATEGIES = ["fixed", "shortcut", "distance"]


def make_driver(strategy: str, track: Track) -> Driver:
    main_route, detours = stored_routes(track)

    if strategy == "fixed":
        return FixedRouteAI(main_route, detours)
    if strategy == "shortcut":
        return ShortcutAI(main_route, detours)

    return ShortestDistanceAI(distance_model(track, RULES, load_presets()))


def rules_with_start_fuel(start_fuel: int):
    return replace(RULES, fuel=replace(RULES.fuel, start_fuel=start_fuel))


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_blocked_road_is_driven_round_and_every_lap_finishes(strategy):
    track = tiny_track(BLOCK_ROAD_1)
    engine = run(one_racer(track, make_driver(strategy, track)))

    assert "RACER_WAITING" not in labels(engine)
    assert engine.results[0].laps_done == track.laps and not engine.results[0].is_dnf


@pytest.mark.parametrize("strategy", ["fixed", "shortcut"])
def test_stored_route_opponent_waits_when_there_is_no_detour(strategy):
    script = [
        {"time": 0.0, "kind": "road_blockage", "target": 0},
        {"time": 5.0, "kind": "road_blockage", "target": 0, "action": "end"},
    ]
    track = tiny_track(script)
    main_route, _detours = stored_routes(track)
    driver = FixedRouteAI(main_route, {}) if strategy == "fixed" else ShortcutAI(main_route, {})

    engine = run(one_racer(track, driver), seconds=16.0)

    assert labels(engine)[:3] == ["RACER_WAITING", "RESUME", "CHECKPOINT_PASSED"]


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_refuels_once_below_the_threshold(strategy):
    track = tiny_track()
    engine = run(one_racer(track, make_driver(strategy, track), rules_with_start_fuel(30)))

    # 11 units to reach the station leave 19, under 25% of the tank: fill by the purchase cap.
    refuels = [line for line in engine.log.lines if "|REFUEL_START|" in line]
    assert refuels[0].endswith(f"amount={RULES.fuel.max_purchase}|vertex_id=3")


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_no_refuel_when_the_tank_covers_the_race(strategy):
    track = tiny_track()
    engine = run(one_racer(track, make_driver(strategy, track)))

    assert refuel_vertices(engine) == []


def test_shortcut_opponent_takes_a_legal_shortcut_the_fixed_one_ignores():
    track = tiny_track(has_bypass=True)
    shortcut_race = run(one_racer(track, make_driver("shortcut", track)))
    fixed_race = run(one_racer(tiny_track(has_bypass=True), make_driver("fixed", track)))

    assert shortcut_race.results[0].finish_time < fixed_race.results[0].finish_time


def test_shortcut_that_skips_a_checkpoint_is_not_taken():
    track = tiny_track()
    engine = one_racer(track, make_driver("shortcut", track))
    engine.start()

    # Edge 4 runs 0 -> 2 and would skip checkpoint 1.
    assert engine.slots[0].driver.choose_next_edge(engine, engine.slots[0].racer) == 0


def test_closed_shortcut_is_not_taken():
    closed = [{"time": 0.0, "kind": "shortcut_toggle", "target": 6, "action": "close"}]
    shortcut_race = run(one_racer(tiny_track(closed, True), make_driver("shortcut", tiny_track())))
    fixed_race = run(one_racer(tiny_track(closed, True), make_driver("fixed", tiny_track())))

    assert shortcut_race.results[0].finish_time == fixed_race.results[0].finish_time


def test_distance_opponent_re_plans_after_any_event():
    oil_on_dead_end = [{"time": 1.0, "kind": "oil_spill", "target": 5}]
    track = tiny_track(oil_on_dead_end)
    engine = run(one_racer(track, make_driver("distance", track)), seconds=2.0)

    assert "REROUTE" in labels(engine)


def test_distance_opponent_heads_for_the_nearest_station_when_low():
    track = tiny_track(has_bypass=True)
    engine = run(one_racer(track, make_driver("distance", track), rules_with_start_fuel(20)))

    # Its shortest lap uses the bypass and skips the station, so it must turn off to refuel.
    assert refuel_vertices(engine)[:1] == ["vertex_id=3"]
    assert engine.results[0].laps_done == track.laps


def test_distance_opponent_skips_the_station_when_its_fuel_covers_the_race():
    track = tiny_track(has_bypass=True)
    engine = run(one_racer(track, make_driver("distance", track), rules_with_start_fuel(24)))

    # Two bypass laps cost 12 each: under the threshold, but enough to finish.
    assert refuel_vertices(engine) == []
    assert engine.results[0].laps_done == track.laps


def test_shortcut_opponent_falls_back_to_the_main_route_when_its_shortcut_closes():
    track = tiny_track(has_bypass=True)
    engine = one_racer(track, make_driver("shortcut", track))
    engine.start()
    driver = engine.slots[0].driver
    racer = engine.slots[0].racer

    # At checkpoint 2 on the first lap, it plans the bypass 2 -> 0, which then closes.
    racer.current_vertex = 2
    driver.route = [2, 3, 0, 1, 2, 3]
    assert driver.choose_next_edge(engine, racer) == 6

    track.graph.set_edge_status(6, EdgeStatus.BLOCKED)
    assert driver.choose_next_edge(engine, racer) == 2


def test_detour_is_driven_backwards_when_the_road_is_crossed_the_other_way():
    track = load_track(TRACKS_DIR / "circuit_city.json")
    main_route, detours = stored_routes(track)
    driver = FixedRouteAI(main_route, detours)

    # The City lap crosses road 16 from vertex 14 first, then back from vertex 8.
    track.graph.set_edge_status(16, EdgeStatus.BLOCKED)
    driver.route = [16]

    assert driver.take_detour(track.graph, 8)
    assert driver.route == list(reversed(detours[16]))
