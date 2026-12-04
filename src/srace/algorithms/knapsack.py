"""0/1 knapsack for optional pickups: the exact DP and the quick greedy pick.
Cost is whole budget units (tenths of a second of detour); benefit is any number."""

from dataclasses import dataclass
from fractions import Fraction

from srace.algorithms.heap import MinHeap
from srace.core.instrumentation import Counters, Tracer, record


@dataclass(slots=True, frozen=True)
class KnapsackItem:
    item_id: int
    cost: int
    benefit: float


def check_inputs(items: list[KnapsackItem], budget: int) -> None:
    if budget < 0:
        raise ValueError("budget must not be negative")

    for item in items:
        if item.cost < 0:
            raise ValueError(f"item {item.item_id} has a negative cost")


def dp_knapsack(
    items: list[KnapsackItem],
    budget: int,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> tuple[float, list[int], list[list[float]]]:
    """Best total benefit within the budget, the chosen item ids and the full DP table.
    Time O(n * B), space O(n * B)."""
    check_inputs(items, budget)
    table = [[0] * (budget + 1)]

    for row in range(1, len(items) + 1):
        table.append(fill_row(table[row - 1], items[row - 1], row, counters, tracer))

    chosen = trace_back(items, table, budget, counters, tracer)

    return table[len(items)][budget], chosen, table


def fill_row(
    previous: list[float],
    item: KnapsackItem,
    row: int,
    counters: Counters | None,
    tracer: Tracer | None,
) -> list[float]:
    """table[row][b] = max(skip the item, take it and add its benefit to the row above)."""
    is_instrumented = counters is not None or tracer is not None
    current = []

    for col in range(len(previous)):
        value = previous[col]
        is_taken = False

        if item.cost <= col and previous[col - item.cost] + item.benefit > value:
            value = previous[col - item.cost] + item.benefit
            is_taken = True

        current.append(value)

        if is_instrumented:
            payload = {"row": row, "col": col, "value": value, "took": is_taken}
            record("dp_cell", payload, counters, tracer)

    return current


def trace_back(
    items: list[KnapsackItem],
    table: list[list[float]],
    budget: int,
    counters: Counters | None,
    tracer: Tracer | None,
) -> list[int]:
    """Walk up from the last cell; a value change between rows means the item was taken."""
    is_instrumented = counters is not None or tracer is not None
    chosen = []
    col = budget

    for row in range(len(items), 0, -1):
        is_taken = table[row][col] != table[row - 1][col]

        if is_instrumented:
            record("visit", {"row": row, "col": col, "took": is_taken}, counters, tracer)

        if is_taken:
            chosen.append(items[row - 1].item_id)
            col -= items[row - 1].cost

    chosen.reverse()

    return chosen


def greedy_order_key(item: KnapsackItem) -> tuple:
    # Free items with benefit go first; then the best benefit per cost; ties to the lower id.
    if item.cost == 0:
        return (0, 0, item.item_id)

    ratio = Fraction(item.benefit) / item.cost

    return (1, -ratio, item.item_id)


def greedy_knapsack(
    items: list[KnapsackItem],
    budget: int,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> tuple[float, list[int]]:
    """Take items by best benefit-per-cost while they fit. Fast but not always optimal.
    Time O(n log n), space O(n)."""
    check_inputs(items, budget)
    is_instrumented = counters is not None or tracer is not None

    heap = MinHeap(key=greedy_order_key, counters=counters, tracer=tracer)
    for item in items:
        if item.benefit > 0:
            heap.push(item)

    taken_ids = set()
    total_benefit = 0
    budget_left = budget

    while not heap.is_empty():
        item = heap.pop()
        is_taken = item.cost <= budget_left

        if is_taken:
            taken_ids.add(item.item_id)
            total_benefit += item.benefit
            budget_left -= item.cost

        if is_instrumented:
            record("visit", {"item_id": item.item_id, "took": is_taken}, counters, tracer)

    return total_benefit, ids_in_input_order(items, taken_ids)


def ids_in_input_order(items: list[KnapsackItem], taken_ids: set[int]) -> list[int]:
    chosen = []

    for item in items:
        if item.item_id in taken_ids:
            chosen.append(item.item_id)

    return chosen
