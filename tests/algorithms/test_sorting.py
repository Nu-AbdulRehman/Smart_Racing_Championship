import math
import random
from dataclasses import dataclass
from functools import cmp_to_key

from hypothesis import given
from hypothesis import strategies as st

from srace.algorithms.sorting import heap_sort, merge_sort, quick_sort
from srace.core.comparator import ChampionshipComparator
from srace.core.instrumentation import Counters, Tracer

SORTS = (merge_sort, quick_sort, heap_sort)


@dataclass
class Entry:
    racer_id: int
    points: int = 0
    wins: int = 0
    position_sum: int = 0
    fastest_lap: float | None = None


def compare_ints(first: int, second: int) -> int:
    if first < second:
        return -1

    if first > second:
        return 1

    return 0


def oracle(records: list, cmp) -> list:
    return sorted(records, key=cmp_to_key(cmp))


entries = st.builds(
    Entry,
    racer_id=st.integers(0, 1000),
    points=st.integers(0, 5),
    wins=st.integers(0, 2),
    position_sum=st.integers(0, 4),
    fastest_lap=st.none() | st.sampled_from([60.0, 61.5]),
)


@given(st.lists(st.integers(-50, 50), max_size=60))
def test_sorts_match_oracle_on_ints(values):
    for sort in SORTS:
        assert sort(values, compare_ints) == oracle(values, compare_ints)


@given(st.lists(st.integers(0, 3), max_size=80))
def test_duplicate_heavy_ints(values):
    for sort in SORTS:
        assert sort(values, compare_ints) == oracle(values, compare_ints)


@given(st.lists(entries, max_size=40))
def test_sorts_match_oracle_on_entries(records):
    compare = ChampionshipComparator()
    expected = oracle(records, compare)

    for sort in SORTS:
        assert sort(records, compare) == expected


def test_sorted_reverse_empty_and_singleton():
    ascending = list(range(300))
    descending = ascending[::-1]

    for sort in SORTS:
        assert sort(ascending, compare_ints) == ascending
        assert sort(descending, compare_ints) == ascending
        assert sort([], compare_ints) == []
        assert sort([7], compare_ints) == [7]


def test_quick_sort_stays_n_log_n_on_ordered_input():
    values = list(range(20000))
    budget = 3 * len(values) * math.log2(len(values))

    for ordered in (values, values[::-1]):
        counters = Counters()
        assert quick_sort(ordered, compare_ints, counters=counters) == values
        assert counters.get("compare") < budget


def test_quick_sort_is_deterministic_for_a_seed():
    values = [5, 1, 4, 1, 5, 9, 2, 6]

    assert quick_sort(values, compare_ints, rng=random.Random(3)) == sorted(values)


def test_racer_id_breaks_full_tie():
    tied = [Entry(3, points=10), Entry(1, points=10), Entry(2, points=10)]

    for sort in SORTS:
        ranked = sort(tied, ChampionshipComparator())
        assert [entry.racer_id for entry in ranked] == [1, 2, 3]


def test_input_is_not_modified():
    values = [3, 1, 2]

    for sort in SORTS:
        sort(values, compare_ints)
        assert values == [3, 1, 2]


def test_merge_sort_is_stable():
    pairs = [(1, "a"), (0, "b"), (1, "c"), (0, "d")]

    def compare_first(first: tuple, second: tuple) -> int:
        return compare_ints(first[0], second[0])

    assert merge_sort(pairs, compare_first) == [(0, "b"), (0, "d"), (1, "a"), (1, "c")]


def test_counters_and_trace_are_recorded():
    values = [5, 3, 8, 1, 9, 2]

    for sort in SORTS:
        counters = Counters()
        tracer = Tracer()
        sort(values, compare_ints, counters=counters, tracer=tracer)

        assert counters.get("compare") > 0
        assert len(tracer) > 0
        assert tracer.steps[-1].counters == counters.snapshot()
