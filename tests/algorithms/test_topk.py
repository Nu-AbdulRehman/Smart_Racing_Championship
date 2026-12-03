from functools import cmp_to_key

from hypothesis import given
from hypothesis import strategies as st

from srace.algorithms.topk import top_k_heapify, top_k_sized_heap
from srace.core.comparator import ChampionshipComparator
from srace.core.instrumentation import Counters, Tracer
from tests.algorithms.test_sorting import Entry, compare_ints, entries

TOP_K = (top_k_sized_heap, top_k_heapify)


@given(st.lists(st.integers(-20, 20), max_size=50), st.integers(-2, 60))
def test_top_k_is_prefix_of_full_sort(values, k):
    expected = sorted(values, key=cmp_to_key(compare_ints))[: max(k, 0)]

    for top_k in TOP_K:
        assert top_k(values, k, compare_ints) == expected


@given(st.lists(entries, max_size=30), st.integers(0, 35))
def test_top_k_on_entries(records, k):
    compare = ChampionshipComparator()
    expected = sorted(records, key=cmp_to_key(compare))[:k]

    for top_k in TOP_K:
        assert top_k(records, k, compare) == expected


def test_edge_cases():
    for top_k in TOP_K:
        assert top_k([], 3, compare_ints) == []
        assert top_k([4, 2], 0, compare_ints) == []
        assert top_k([4, 2], 5, compare_ints) == [2, 4]


def test_racer_id_tie_decides_cut():
    tied = [Entry(4, points=9), Entry(2, points=9), Entry(3, points=9)]

    for top_k in TOP_K:
        ranked = top_k(tied, 2, ChampionshipComparator())
        assert [entry.racer_id for entry in ranked] == [2, 3]


def test_counters_and_trace_are_recorded():
    for top_k in TOP_K:
        counters = Counters()
        tracer = Tracer()
        top_k([5, 3, 8, 1, 9, 2], 2, compare_ints, counters=counters, tracer=tracer)

        assert counters.get("compare") > 0
        assert len(tracer) > 0
