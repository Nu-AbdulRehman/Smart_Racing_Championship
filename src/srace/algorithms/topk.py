"""Top-k records under one comparator, best first, without sorting everything.
Two variants: a size-k heap over a stream, and heapify-all then extract k."""

from collections.abc import Callable
from typing import Any

from srace.algorithms.heap import MinHeap
from srace.core.instrumentation import Counters, Tracer, record

Comparator = Callable[[Any, Any], int]


def top_k_sized_heap(
    records: list,
    k: int,
    cmp: Comparator,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> list:
    """Keep the k best seen so far in a heap whose top is the worst of them.
    Time O(n log k), space O(k)."""
    if k <= 0:
        return []

    is_instrumented = counters is not None or tracer is not None

    def worst_first(first: Any, second: Any) -> int:
        return cmp(second, first)

    heap = MinHeap(cmp=worst_first, counters=counters, tracer=tracer)

    for index, item in enumerate(records):
        if len(heap) < k:
            heap.push(item)
            continue

        if is_instrumented:
            record("compare", {"incoming": index}, counters, tracer)

        if cmp(item, heap.peek()) < 0:
            heap.pop()
            heap.push(item)

    return drain_worst_first(heap)


def drain_worst_first(heap: MinHeap) -> list:
    ranked = []
    while not heap.is_empty():
        ranked.append(heap.pop())

    ranked.reverse()

    return ranked


def top_k_heapify(
    records: list,
    k: int,
    cmp: Comparator,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> list:
    """Heapify every record bottom-up, then pop the k best.
    Time O(n + k log n), space O(n)."""
    heap = MinHeap(cmp=cmp, counters=counters, tracer=tracer)
    heap.heapify(list(records))

    ranked = []
    while len(ranked) < k and not heap.is_empty():
        ranked.append(heap.pop())

    return ranked
