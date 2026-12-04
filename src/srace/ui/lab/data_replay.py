"""Rebuilds the bars, heap, DP table and greedy list views after the first `index` steps.
Heap pops are traced after their sift-down, so the removal is placed where that sift starts."""

from dataclasses import dataclass, field
from typing import Any

from srace.ui.lab.runs import LabRun


@dataclass(slots=True)
class ArrayState:
    values: list[Any]
    compared: list[int] = field(default_factory=list)
    changed: list[int] = field(default_factory=list)
    pivot: int | None = None
    region: tuple[int, int] | None = None
    output: list[Any] = field(default_factory=list)


def merge_state(run: LabRun, index: int) -> ArrayState:
    # Each merge pass writes every position once, in order, from the previous pass.
    source = list(run.data["records"])
    target = list(source)
    state = ArrayState(target)
    writes = 0

    for step in run.steps[:index]:
        state.compared = []
        state.changed = []

        if step.kind == "compare":
            state.compared = [step.payload["i"], step.payload["j"]]

        if step.kind == "write":
            target[step.payload["index"]] = source[step.payload["source"]]
            state.changed = [step.payload["index"]]
            writes += 1

            if writes % len(source) == 0:
                source = list(target)

    return state


def quick_state(run: LabRun, index: int) -> ArrayState:
    values = list(run.data["records"])
    state = ArrayState(values)

    for step in run.steps[:index]:
        payload = step.payload
        state.compared = []
        state.changed = []

        # The pivot is swapped to `low` before its step is recorded.
        if step.kind == "pivot":
            state.pivot = payload["low"]
            state.region = (payload["low"], payload["high"])
        elif step.kind == "compare":
            state.compared = [payload["i"]]
            if "j" in payload:
                state.compared.append(payload["j"])
        elif step.kind == "swap":
            first, second = payload["i"], payload["j"]
            values[first], values[second] = values[second], values[first]
            state.changed = [first, second]

            # The pivot marker follows the pivot record when it is swapped.
            if state.pivot == first:
                state.pivot = second
            elif state.pivot == second:
                state.pivot = first

    return state


def remove_root(values: list, output: list) -> None:
    output.append(values[0])
    last = values.pop()

    if values:
        values[0] = last


def upcoming_pop(steps: list, start: int) -> Any:
    """Item of the heap_pop that ends the compare/swap run starting at `start`, if any."""
    for step in steps[start:]:
        if step.kind == "heap_pop":
            return step.payload["item"]

        if step.kind not in ("compare", "swap"):
            return None

    return None


def starts_pop(steps: list, position: int, values: list) -> bool:
    return bool(values) and upcoming_pop(steps, position) is values[0]


def heap_state(run: LabRun, index: int) -> ArrayState:
    values = list(run.data.get("initial", []))
    state = ArrayState(values)
    is_removed = False

    for position, step in enumerate(run.steps[:index]):
        state.compared = []
        state.changed = []
        payload = step.payload

        if step.kind == "swap":
            first, second = payload
            # A sift-down from the root right before a pop of the current root is that pop.
            if (
                first == 0
                and not is_removed
                and values
                and upcoming_pop(run.steps, position) is values[0]
            ):
                remove_root(values, state.output)
                is_removed = True

            values[first], values[second] = values[second], values[first]
            state.changed = [first, second]

        elif step.kind == "compare" and isinstance(payload, tuple):
            state.compared = list(payload)
        elif step.kind == "heap_push":
            values.append(payload["item"])
            state.changed = [len(values) - 1]
        elif step.kind == "heap_pop":
            if not is_removed:
                remove_root(values, state.output)

            is_removed = False

    return state


@dataclass(slots=True)
class TableState:
    cells: dict[tuple[int, int], float] = field(default_factory=dict)
    current: tuple[int, int] | None = None
    chosen: list[tuple[int, int]] = field(default_factory=list)


def table_state(run: LabRun, index: int) -> TableState:
    state = TableState()

    for step in run.steps[:index]:
        cell = (step.payload["row"], step.payload["col"])
        state.current = cell

        if step.kind == "dp_cell":
            state.cells[cell] = step.payload["value"]
        if step.kind == "visit" and step.payload["took"]:
            state.chosen.append(cell)

    return state


@dataclass(slots=True)
class ListState:
    order: list[Any] = field(default_factory=list)
    taken: list[int] = field(default_factory=list)
    current: int | None = None


def greedy_state(run: LabRun, index: int) -> ListState:
    state = ListState()

    for step in run.steps[:index]:
        if step.kind == "heap_pop":
            state.order.append(step.payload["item"])

        if step.kind == "visit":
            state.current = step.payload["item_id"]
            if step.payload["took"]:
                state.taken.append(step.payload["item_id"])

    return state
