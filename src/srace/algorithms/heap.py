"""Binary min-heap used by the event scheduler, Dijkstra, A*, Prim, Heap Sort and top-k.
Equal keys leave in insertion order, so every run pops in the same order."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from srace.core.instrumentation import Counters, Tracer, record


@dataclass(slots=True, eq=False)
class HeapHandle:
    """Returned by push so the caller can cancel that entry later."""

    item: Any
    key: Any
    sequence: int
    is_cancelled: bool = False
    is_in_heap: bool = True


class MinHeap:
    """Orders by cmp(a, b) if given, else by key(item), else by the item itself.
    Cancel is lazy: the entry stays in the array until it reaches the top."""

    def __init__(
        self,
        key: Callable[[Any], Any] | None = None,
        cmp: Callable[[Any, Any], int] | None = None,
        counters: Counters | None = None,
        tracer: Tracer | None = None,
    ) -> None:
        self.key = key
        self.cmp = cmp
        self.counters = counters
        self.tracer = tracer
        self.is_instrumented = counters is not None or tracer is not None

        self.entries: list[HeapHandle] = []
        self.next_sequence = 0
        self.live_count = 0

    def __len__(self) -> int:
        return self.live_count

    def is_empty(self) -> bool:
        return self.live_count == 0

    def push(self, item: Any) -> HeapHandle:
        """Add one item. Time O(log n)."""
        handle = self.make_handle(item)
        self.entries.append(handle)
        self.live_count += 1

        if self.is_instrumented:
            record("heap_push", {"item": item, "index": len(self.entries) - 1}, *self.hooks())

        self.sift_up(len(self.entries) - 1)

        return handle

    def pop(self) -> Any:
        """Remove and return the smallest live item. Amortized time O(log n)."""
        self.discard_cancelled_top()

        if not self.entries:
            raise IndexError("pop from an empty heap")

        top = self.remove_top()
        self.live_count -= 1

        if self.is_instrumented:
            record("heap_pop", {"item": top.item}, *self.hooks())

        return top.item

    def peek(self) -> Any:
        self.discard_cancelled_top()

        if not self.entries:
            raise IndexError("peek at an empty heap")

        return self.entries[0].item

    def cancel(self, handle: HeapHandle) -> bool:
        """Mark an entry as cancelled; returns False if it was already gone. Time O(1)."""
        if handle.is_cancelled or not handle.is_in_heap:
            return False

        handle.is_cancelled = True
        self.live_count -= 1

        return True

    def heapify(self, items: list) -> list[HeapHandle]:
        """Replace the contents with items, building bottom-up. Time O(n)."""
        handles = []

        for item in items:
            handles.append(self.make_handle(item))

        self.entries = list(handles)
        self.live_count = len(handles)

        for index in range(len(self.entries) // 2 - 1, -1, -1):
            self.sift_down(index)

        return handles

    def array_view(self) -> list:
        """Items in array order, cancelled ones included, for the Lab heap panel."""
        items = []

        for handle in self.entries:
            items.append(handle.item)

        return items

    def make_handle(self, item: Any) -> HeapHandle:
        key = item

        if self.key is not None:
            key = self.key(item)

        handle = HeapHandle(item, key, self.next_sequence)
        self.next_sequence += 1

        return handle

    def hooks(self) -> tuple[Counters | None, Tracer | None]:
        return self.counters, self.tracer

    def discard_cancelled_top(self) -> None:
        while self.entries and self.entries[0].is_cancelled:
            self.remove_top()

    def remove_top(self) -> HeapHandle:
        top = self.entries[0]
        last = self.entries.pop()

        if self.entries:
            self.entries[0] = last
            self.sift_down(0)

        top.is_in_heap = False

        return top

    def comes_before(self, first_index: int, second_index: int) -> bool:
        first = self.entries[first_index]
        second = self.entries[second_index]

        if self.is_instrumented:
            record("compare", (first_index, second_index), *self.hooks())

        result = self.compare_entries(first, second)
        if result == 0:
            return first.sequence < second.sequence

        return result < 0

    def compare_entries(self, first: HeapHandle, second: HeapHandle) -> int:
        if self.cmp is not None:
            return self.cmp(first.item, second.item)

        if first.key < second.key:
            return -1

        if second.key < first.key:
            return 1

        return 0

    def swap(self, first_index: int, second_index: int) -> None:
        entries = self.entries
        entries[first_index], entries[second_index] = entries[second_index], entries[first_index]

        if self.is_instrumented:
            record("swap", (first_index, second_index), *self.hooks())

    def sift_up(self, index: int) -> None:
        while index > 0:
            parent = (index - 1) // 2

            if not self.comes_before(index, parent):
                return

            self.swap(index, parent)
            index = parent

    def sift_down(self, index: int) -> None:
        size = len(self.entries)

        while True:
            smallest = index
            left = 2 * index + 1
            right = left + 1

            if left < size and self.comes_before(left, smallest):
                smallest = left

            if right < size and self.comes_before(right, smallest):
                smallest = right

            if smallest == index:
                return

            self.swap(index, smallest)
            index = smallest
