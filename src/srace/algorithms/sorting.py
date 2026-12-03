"""Merge Sort, 3-way Quick Sort and Heap Sort over one comparator, best record first.
Every sort returns a new list and leaves the input unchanged."""

import random
from collections.abc import Callable
from typing import Any

from srace.algorithms.heap import MinHeap
from srace.core.instrumentation import Counters, Tracer, record

Comparator = Callable[[Any, Any], int]


def merge_sort(
    records: list, cmp: Comparator, counters: Counters | None = None, tracer: Tracer | None = None
) -> list:
    """Stable bottom-up merge sort.
    Time O(n log n), space O(n)."""
    items = list(records)
    buffer = list(records)
    width = 1

    while width < len(items):
        for start in range(0, len(items), 2 * width):
            middle = min(start + width, len(items))
            end = min(start + 2 * width, len(items))
            merge_runs(items, buffer, (start, middle, end), cmp, counters, tracer)

        items, buffer = buffer, items
        width *= 2

    return items


def merge_runs(
    source: list,
    target: list,
    bounds: tuple[int, int, int],
    cmp: Comparator,
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    start, middle, end = bounds
    is_instrumented = counters is not None or tracer is not None
    left = start
    right = middle

    for write_index in range(start, end):
        take_left = right >= end
        if left < middle and right < end:
            if is_instrumented:
                record("compare", {"i": left, "j": right}, counters, tracer)

            # Ties take the left run, which keeps the sort stable.
            take_left = cmp(source[left], source[right]) <= 0

        if take_left and left < middle:
            source_index = left
            left += 1
        else:
            source_index = right
            right += 1

        target[write_index] = source[source_index]
        if is_instrumented:
            record("write", {"index": write_index, "source": source_index}, counters, tracer)


def quick_sort(
    records: list,
    cmp: Comparator,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
    rng: random.Random | None = None,
) -> list:
    """3-way Quick Sort, pivot = median of three seeded sample positions, explicit stack.
    Time O(n log n) expected on every input order, O(n^2) worst; stack space O(log n)."""
    items = list(records)
    pending = [(0, len(items) - 1)]

    # Fixed lo/mid/hi samples degrade on sorted input after 3-way swaps; seeded samples do not.
    if rng is None:
        rng = random.Random(0)

    while pending:
        low, high = pending.pop()
        if low >= high:
            continue

        pivot_index = median_of_three(items, low, high, cmp, rng, counters, tracer)
        less_end, greater_start = partition_three_way(
            items, (low, pivot_index, high), cmp, counters, tracer
        )

        # Push the larger side first so the smaller side is handled next.
        left_range = (low, less_end - 1)
        right_range = (greater_start + 1, high)
        if less_end - low > high - greater_start:
            pending.append(left_range)
            pending.append(right_range)
        else:
            pending.append(right_range)
            pending.append(left_range)

    return items


def partition_three_way(
    items: list,
    bounds: tuple[int, int, int],
    cmp: Comparator,
    counters: Counters | None,
    tracer: Tracer | None,
) -> tuple[int, int]:
    """Split items[low..high] into less, equal and greater than items[pivot_index].
    Returns the first and last index of the equal block."""
    low, pivot_index, high = bounds
    is_instrumented = counters is not None or tracer is not None
    swap_items(items, low, pivot_index, counters, tracer)
    pivot = items[low]

    if is_instrumented:
        record("pivot", {"low": low, "high": high, "index": pivot_index}, counters, tracer)

    less_end = low
    current = low + 1
    greater_start = high

    while current <= greater_start:
        result = compare_items(items, current, pivot, cmp, counters, tracer)
        if result < 0:
            swap_items(items, less_end, current, counters, tracer)
            less_end += 1
            current += 1
        elif result > 0:
            swap_items(items, current, greater_start, counters, tracer)
            greater_start -= 1
        else:
            current += 1

    if is_instrumented:
        bounds = {"low": low, "less_end": less_end, "greater_start": greater_start, "high": high}
        record("partition", bounds, counters, tracer)

    return less_end, greater_start


def median_of_three(
    items: list,
    low: int,
    high: int,
    cmp: Comparator,
    rng: random.Random,
    counters: Counters | None,
    tracer: Tracer | None,
) -> int:
    first = rng.randint(low, high)
    second = rng.randint(low, high)
    third = rng.randint(low, high)

    # Order the three indexes by their items; the middle one is the median.
    if compare_at(items, second, first, cmp, counters, tracer) < 0:
        first, second = second, first

    if compare_at(items, third, second, cmp, counters, tracer) < 0:
        second, third = third, second

        if compare_at(items, second, first, cmp, counters, tracer) < 0:
            first, second = second, first

    return second


def compare_at(
    items: list,
    first: int,
    second: int,
    cmp: Comparator,
    counters: Counters | None,
    tracer: Tracer | None,
) -> int:
    if counters is not None or tracer is not None:
        record("compare", {"i": first, "j": second}, counters, tracer)

    return cmp(items[first], items[second])


def compare_items(
    items: list,
    index: int,
    pivot: Any,
    cmp: Comparator,
    counters: Counters | None,
    tracer: Tracer | None,
) -> int:
    if counters is not None or tracer is not None:
        record("compare", {"i": index, "pivot": True}, counters, tracer)

    return cmp(items[index], pivot)


def swap_items(
    items: list, first: int, second: int, counters: Counters | None, tracer: Tracer | None
) -> None:
    if first == second:
        return

    items[first], items[second] = items[second], items[first]

    if counters is not None or tracer is not None:
        record("swap", {"i": first, "j": second}, counters, tracer)


def heap_sort(
    records: list, cmp: Comparator, counters: Counters | None = None, tracer: Tracer | None = None
) -> list:
    """Build a min-heap bottom-up with the comparator, then extract every record.
    Time O(n log n), space O(n)."""
    heap = MinHeap(cmp=cmp, counters=counters, tracer=tracer)
    heap.heapify(list(records))

    ranked = []
    while not heap.is_empty():
        ranked.append(heap.pop())

    return ranked
