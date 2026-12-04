from dataclasses import replace
from pathlib import Path

import pytest

from srace.core.models import RacerStatus
from srace.core.track_io import load_track
from srace.engine.bus import GameEvent, GameEventType
from srace.engine.headless import run_race
from tests.engine.race_helpers import (
    RULES,
    FixedRoute,
    full_field,
    labels,
    one_racer,
    run,
    tiny_track,
)

HARBOR = Path(__file__).resolve().parents[2] / "data" / "tracks" / "circuit_harbor.json"


def low_fuel_rules(start_fuel: int):
    return replace(RULES, fuel=replace(RULES.fuel, start_fuel=start_fuel))


def test_first_step_publishes_race_start_then_tick_with_a_snapshot():
    engine = full_field(tiny_track())
    received = []
    engine.bus.subscribe(received.append)

    engine.step(engine.fixed_dt)

    assert [event.kind for event in received] == [GameEventType.RACE_START, GameEventType.TICK]
    snapshot = received[1].payload["snapshot"]
    assert snapshot.tick == 1 and len(snapshot.racers) == 4

    places = sorted(racer.position for racer in snapshot.racers)
    assert places == [1, 2, 3, 4]


def test_full_field_finishes_every_lap_and_ranks_the_results():
    engine = run(full_field(tiny_track()))
    finish_events = []

    for result in engine.results:
        assert result.laps_done == 2 and not result.is_dnf
        finish_events.append(result.finish_time)

    assert [result.position for result in engine.results] == [1, 2, 3, 4]
    assert finish_events == sorted(finish_events)
    assert labels(engine, None)[-1] == "RACE_FINISH"


def test_same_circuit_gives_the_same_log_hash_twice():
    track_file = HARBOR

    first = run_race(load_track(track_file), RULES)
    second = run_race(load_track(track_file), RULES)

    assert first.log.digest() == second.log.digest()
    assert all(result.laps_done == 3 for result in first.results)


def test_finished_race_does_not_advance():
    engine = run(full_field(tiny_track()))
    finished_at = engine.time

    engine.step(1.0)

    assert engine.time == finished_at


def test_blocked_road_with_no_way_round_waits_then_retires():
    blockage = [{"time": 0.0, "kind": "road_blockage", "target": 0}]
    engine = run(one_racer(tiny_track(blockage), FixedRoute([0])))

    assert labels(engine) == ["RACER_WAITING", "DNF"]
    assert engine.time == pytest.approx(RULES.recovery.max_wait, abs=0.05)
    assert engine.results[0].is_dnf


def test_waiting_car_moves_on_once_the_road_clears():
    script = [
        {"time": 0.0, "kind": "road_blockage", "target": 0},
        {"time": 5.0, "kind": "road_blockage", "target": 0, "action": "end"},
    ]
    engine = run(one_racer(tiny_track(script), FixedRoute([0])), seconds=20.0)

    assert labels(engine)[:3] == ["RACER_WAITING", "RESUME", "CHECKPOINT_PASSED"]


def test_car_without_fuel_away_from_a_station_retires():
    engine = run(one_racer(tiny_track(), FixedRoute([0]), low_fuel_rules(2)))

    assert labels(engine) == ["OUT_OF_FUEL", "DNF"]
    assert engine.slots[0].racer.status == RacerStatus.DNF


def test_car_short_for_its_road_waits_when_a_station_is_in_reach():
    # The shortcut costs 5 but the station is one road of 3 away, so the car is not out yet.
    engine = run(one_racer(tiny_track(), FixedRoute([4]), low_fuel_rules(3)), seconds=5.0)

    assert labels(engine) == ["RACER_WAITING"]
    assert engine.slots[0].racer.status == RacerStatus.WAITING


def test_car_still_short_of_fuel_at_the_wait_limit_runs_out():
    # A fixed route never turns off for the station, so the wait ends at max_wait.
    engine = run(one_racer(tiny_track(), FixedRoute([4]), low_fuel_rules(3)))

    assert labels(engine) == ["RACER_WAITING", "OUT_OF_FUEL", "DNF"]
    assert engine.time == pytest.approx(RULES.recovery.max_wait, abs=0.05)


def test_car_drops_nitro_it_cannot_afford_instead_of_retiring():
    engine = run(one_racer(tiny_track(), FixedRoute([0], nitro=True), low_fuel_rules(5)), 12.0)

    assert labels(engine)[:2] == ["FUEL_LOW", "CHECKPOINT_PASSED"]
    assert engine.slots[0].racer.fuel == 2


def test_autopilot_stops_at_the_station_when_the_tank_is_short():
    engine = run(full_field(tiny_track(), low_fuel_rules(12)))
    refuel_lines = []

    for line in engine.log.lines:
        if "|REFUEL_START|" in line:
            refuel_lines.append(line)

    assert refuel_lines and all("vertex_id=3" in line for line in refuel_lines)
    assert all(result.laps_done == 2 for result in engine.results)


def test_nitro_doubles_fuel_use_and_speeds_the_car_up():
    engine = run(one_racer(tiny_track(), FixedRoute([0], nitro=True)), seconds=9.0)
    racer = engine.slots[0].racer

    # 4 s at 15 units/s covers 60 of the 100 units; the last 40 take 4 s at normal speed.
    assert labels(engine)[:3] == ["NITRO_START", "NITRO_END", "CHECKPOINT_PASSED"]
    assert engine.log.lines[3].startswith("8.0000|CHECKPOINT_PASSED")
    assert racer.fuel == RULES.fuel.start_fuel - 6
    assert racer.nitro_charges == RULES.nitro.start_charges - 1


def test_route_change_on_a_planned_road_publishes_reroute():
    oil = [{"time": 0.5, "kind": "oil_spill", "target": 0}]
    engine = full_field(tiny_track(oil))
    reroutes = []

    def keep(event: GameEvent) -> None:
        reroutes.append(event.payload["time_cost"])

    engine.bus.subscribe(keep, GameEventType.REROUTE)
    run(engine, seconds=1.0)

    # The autopilot and the shortest-distance opponent re-plan; stored-route opponents never do.
    assert len(reroutes) == 2


def test_time_limit_is_the_hard_cap_until_someone_finishes():
    engine = full_field(tiny_track())
    assert engine.time_limit() == RULES.race.hard_time_cap

    engine.leader_finish_time = 10.0
    race = RULES.race
    assert engine.time_limit() == race.time_limit_factor * 10.0 + race.time_limit_extra
