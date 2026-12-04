import heapq
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from srace.algorithms.heap import MinHeap
from srace.core.instrumentation import Counters, Tracer


def drain(heap: MinHeap) -> list:
    items = []

    while not heap.is_empty():
        items.append(heap.pop())

    return items


def test_empty_heap_reports_empty():
    heap = MinHeap()

    assert len(heap) == 0
    assert heap.is_empty()

    with pytest.raises(IndexError):
        heap.pop()

    with pytest.raises(IndexError):
        heap.peek()


def test_pop_returns_smallest_first():
    heap = MinHeap()

    for value in [5, 1, 4, 2, 3]:
        heap.push(value)

    assert heap.peek() == 1
    assert drain(heap) == [1, 2, 3, 4, 5]


def test_key_function_orders_records():
    heap = MinHeap(key=lambda event: (event["time"], event["priority"]))

    heap.push({"name": "oil", "time": 2.0, "priority": 3})
    heap.push({"name": "block", "time": 2.0, "priority": 1})
    heap.push({"name": "early", "time": 1.0, "priority": 6})

    names = [event["name"] for event in drain(heap)]
    assert names == ["early", "block", "oil"]


def test_equal_keys_come_out_in_insertion_order():
    heap = MinHeap(key=lambda pair: pair[0])

    for label in "abcdef":
        heap.push((1, label))

    labels = [pair[1] for pair in drain(heap)]
    assert labels == list("abcdef")


def test_cmp_function_orders_records():
    def larger_first(first: int, second: int) -> int:
        if first > second:
            return -1
        if first < second:
            return 1
        return 0

    heap = MinHeap(cmp=larger_first)
    heap.heapify([3, 9, 1, 7])

    assert drain(heap) == [9, 7, 3, 1]


def test_cancelled_entries_are_skipped():
    heap = MinHeap()
    handles = [heap.push(value) for value in [1, 2, 3, 4]]

    assert heap.cancel(handles[0]) is True
    assert heap.cancel(handles[2]) is True

    assert len(heap) == 2
    assert heap.peek() == 2
    assert drain(heap) == [2, 4]


def test_cancel_twice_or_after_pop_does_nothing():
    heap = MinHeap()
    first = heap.push(1)
    second = heap.push(2)

    assert heap.cancel(second) is True
    assert heap.cancel(second) is False

    heap.pop()
    assert heap.cancel(first) is False
    assert heap.is_empty()


def test_cancel_everything_leaves_empty_heap():
    heap = MinHeap()
    handles = heap.heapify([4, 2, 8])

    for handle in handles:
        heap.cancel(handle)

    assert heap.is_empty()
    with pytest.raises(IndexError):
        heap.pop()


def test_heapify_replaces_contents():
    heap = MinHeap()
    heap.push(100)

    heap.heapify([5, 3, 9, 1])

    assert len(heap) == 4
    assert drain(heap) == [1, 3, 5, 9]


def test_array_view_starts_with_minimum():
    heap = MinHeap()
    heap.heapify([7, 2, 5])

    assert heap.array_view()[0] == 2
    assert len(heap.array_view()) == 3


def test_counters_and_trace_steps():
    counters = Counters()
    tracer = Tracer()
    heap = MinHeap(counters=counters, tracer=tracer)

    for value in [3, 2, 1]:
        heap.push(value)
    heap.pop()

    assert counters.get("heap_push") == 3
    assert counters.get("heap_pop") == 1
    assert counters.get("compare") > 0
    assert counters.get("swap") > 0

    kinds = {step.kind for step in tracer.steps}
    assert kinds == {"heap_push", "heap_pop", "compare", "swap"}


def test_no_instrumentation_records_nothing():
    heap = MinHeap()
    heap.push(1)

    assert heap.counters is None
    assert heap.tracer is None


def test_heapify_is_linear_in_compares():
    counters = Counters()
    heap = MinHeap(counters=counters)
    size = 4096

    heap.heapify(list(range(size, 0, -1)))

    assert counters.get("compare") <= 2 * size


def test_push_pop_compares_grow_like_n_log_n():
    counters = Counters()
    heap = MinHeap(counters=counters)
    size = 2048

    for value in range(size, 0, -1):
        heap.push(value)
    drain(heap)

    assert counters.get("compare") <= 3 * size * math.log2(size)


operations = st.lists(
    st.one_of(
        st.tuples(st.just("push"), st.integers(-20, 20)),
        st.tuples(st.just("pop"), st.just(0)),
        st.tuples(st.just("cancel"), st.integers(0, 50)),
    ),
    max_size=120,
)


@given(operations)
def test_matches_heapq_oracle(steps: list):
    heap = MinHeap()
    oracle = []
    handles = []
    cancelled_sequences = set()

    for sequence, (action, value) in enumerate(steps):
        if action == "push":
            handles.append((heap.push(value), sequence))
            heapq.heappush(oracle, (value, sequence))

        if action == "cancel" and handles:
            handle, handle_sequence = handles[value % len(handles)]
            if heap.cancel(handle):
                cancelled_sequences.add(handle_sequence)

        if action == "pop":
            while oracle and oracle[0][1] in cancelled_sequences:
                heapq.heappop(oracle)

            if oracle:
                assert heap.pop() == heapq.heappop(oracle)[0]

        assert len(heap) == len([entry for entry in oracle if entry[1] not in cancelled_sequences])


@given(st.lists(st.tuples(st.integers(0, 5), st.integers(0, 3))))
def test_drain_equals_sorting_keys_with_stable_ties(records: list):
    heap = MinHeap(key=lambda record: record[0])
    heap.heapify(records)

    expected = sorted(records, key=lambda record: record[0])
    assert drain(heap) == expected
