import math
from dataclasses import dataclass
from functools import cmp_to_key

from hypothesis import given
from hypothesis import strategies as st

from srace.core.comparator import ChampionshipComparator


@dataclass
class Entry:
    racer_id: int
    points: int = 0
    wins: int = 0
    position_sum: int = 0
    fastest_lap: float | None = None


def test_more_points_ranks_first():
    compare = ChampionshipComparator()

    assert compare(Entry(1, points=30), Entry(2, points=20)) == -1
    assert compare(Entry(1, points=20), Entry(2, points=30)) == 1


def test_wins_break_points_tie():
    compare = ChampionshipComparator()

    assert compare(Entry(1, points=20, wins=0), Entry(2, points=20, wins=1)) == 1


def test_lower_position_sum_breaks_wins_tie():
    compare = ChampionshipComparator()

    assert compare(Entry(1, position_sum=5), Entry(2, position_sum=7)) == -1


def test_missing_fastest_lap_counts_as_infinite():
    compare = ChampionshipComparator()

    assert compare(Entry(1, fastest_lap=None), Entry(2, fastest_lap=61.5)) == 1
    assert compare(Entry(1, fastest_lap=60.0), Entry(2, fastest_lap=61.5)) == -1


def test_racer_id_is_final_tie_breaker():
    compare = ChampionshipComparator()

    assert compare(Entry(2), Entry(1)) == 1
    assert compare(Entry(1), Entry(2)) == -1
    assert compare(Entry(3), Entry(3)) == 0


def test_comparator_counts_its_calls():
    compare = ChampionshipComparator()
    compare(Entry(1), Entry(2))
    compare(Entry(2), Entry(1))

    assert compare.calls == 2

    compare.reset()

    assert compare.calls == 0


def oracle_key(entry: Entry) -> tuple:
    fastest = entry.fastest_lap if entry.fastest_lap is not None else math.inf
    return (-entry.points, -entry.wins, entry.position_sum, fastest, entry.racer_id)


entries = st.builds(
    Entry,
    racer_id=st.integers(0, 20),
    points=st.integers(0, 50),
    wins=st.integers(0, 3),
    position_sum=st.integers(0, 12),
    fastest_lap=st.none() | st.sampled_from([60.0, 61.5, 70.25]),
)


@given(st.lists(entries, max_size=30))
def test_matches_key_oracle(records):
    compare = ChampionshipComparator()

    ranked = sorted(records, key=cmp_to_key(compare))

    assert [oracle_key(entry) for entry in ranked] == sorted(oracle_key(e) for e in records)


@given(entries, entries)
def test_antisymmetric(first, second):
    compare = ChampionshipComparator()

    assert compare(first, second) == -compare(second, first)
