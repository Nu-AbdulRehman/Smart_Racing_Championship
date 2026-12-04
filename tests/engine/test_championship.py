import pytest

from srace.core.models import Racer, RaceResult
from srace.core.rules import load_rules
from srace.engine.bus import EventBus, GameEventType
from srace.engine.championship import (
    Championship,
    championship_tracks,
    projected_top_k,
    run_championship,
    score_race,
)

RULES = load_rules()


def result(racer_id: int, position: int, lap: float | None, is_dnf: bool = False) -> RaceResult:
    finish = None if is_dnf else 100.0 + position
    return RaceResult(racer_id, "test", position, finish, 3, 30, lap, is_dnf)


def field_of(count: int) -> list[Racer]:
    racers = []
    for racer_id in range(count):
        racers.append(Racer(racer_id, f"Racer {racer_id}"))

    return racers


def test_points_follow_the_table_and_fastest_lap_earns_the_bonus():
    results = [result(2, 1, 30.0), result(0, 2, 29.0), result(1, 3, None), result(3, 4, 29.0)]

    score_race(results, RULES.points)

    assert [entry.points for entry in results] == [25, 19, 15, 12]


def test_positions_past_the_table_score_nothing():
    results = []
    for position in range(1, 13):
        results.append(result(position, position, None))

    score_race(results, RULES.points)

    assert results[-1].points == 0
    assert results[9].points == 1


def test_entries_collect_points_wins_positions_and_best_lap():
    championship = Championship(RULES, field_of(2))
    championship.record_race([result(0, 1, 31.0), result(1, 2, 30.0)])
    championship.record_race([result(1, 1, 32.0), result(0, 2, 28.0)])

    first = championship.entry(0)

    assert (first.points, first.wins, first.position_sum) == (25 + 19, 1, 3)
    assert first.fastest_lap == 28.0
    assert first.races == 2


def test_a_dnf_in_first_place_is_not_a_win():
    championship = Championship(RULES, field_of(2))
    championship.record_race([result(0, 1, None, is_dnf=True), result(1, 2, None, is_dnf=True)])

    assert championship.entry(0).wins == 0


def test_equal_points_fall_back_to_the_comparator_tie_breakers():
    championship = Championship(RULES, field_of(3))
    for entry in championship.entries:
        entry.points = 10

    standings = championship.standings()

    assert [entry.racer_id for entry in standings] == [0, 1, 2]


@pytest.mark.parametrize("k", [1, 2, 4])
def test_projection_adds_points_for_the_current_position(k):
    championship = Championship(RULES, field_of(4))
    championship.entry(3).points = 20

    top = projected_top_k(championship, {0: 1, 1: 2, 2: 3, 3: 4}, k)

    assert [entry.racer_id for entry in top] == [3, 0, 1, 2][:k]
    assert championship.entry(0).points == 0


def test_full_championship_runs_headless_and_every_sort_agrees():
    bus = EventBus()
    champions = []
    bus.subscribe(champions.append)

    championship = run_championship(RULES, championship_tracks(), bus)

    assert len(championship.rounds) == 3
    assert championship.rankings_agree()

    leader = championship.standings("quick")[0]
    announced = [event for event in champions if event.kind == GameEventType.CHAMPION]
    assert announced[0].racer_id == leader.racer_id

    total = 0
    for entry in championship.entries:
        total += entry.points
    assert total == 3 * (25 + 18 + 15 + 12 + RULES.points.fastest_lap_bonus)


def test_top_k_is_the_prefix_of_the_standings():
    championship = Championship(RULES, field_of(4))
    championship.record_race(
        [result(2, 1, 30.0), result(0, 2, 31.0), result(3, 3, 32.0), result(1, 4, 33.0)]
    )

    assert championship.top_k(2) == championship.standings("heap")[:2]
