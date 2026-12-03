"""Runs each algorithm once with a Tracer on the Lab inputs and keeps the trace.
These are the same functions the game calls; the Lab never re-implements them."""

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from srace.algorithms import knapsack, mst, refuel, sorting, topk, traversal
from srace.algorithms.backtracking import place
from srace.algorithms.heap import MinHeap
from srace.algorithms.shortest_path import astar, dijkstra
from srace.algorithms.track_generator import load_generator_settings, placement_constraints
from srace.core.comparator import ChampionshipComparator
from srace.core.instrumentation import Counters, Tracer, TraceStep
from srace.ui.lab.inputs import LabInputs, make_astar_heuristic


@dataclass(slots=True)
class LabRun:
    algorithm: str
    steps: list[TraceStep]
    result: Any
    data: dict[str, Any] = field(default_factory=dict)


def traced(algorithm: str, call: Callable, data: dict[str, Any] | None = None) -> LabRun:
    counters = Counters()
    tracer = Tracer()
    result = call(counters, tracer)

    return LabRun(algorithm, tracer.steps, result, data or {})


def run_bfs(inputs: LabInputs) -> LabRun:
    def call(counters, tracer):
        return traversal.bfs(inputs.track.graph, inputs.source, None, counters, tracer)

    return traced("bfs", call)


def run_dfs(inputs: LabInputs) -> LabRun:
    def call(counters, tracer):
        return traversal.dfs(inputs.track.graph, inputs.source, counters, tracer)

    return traced("dfs", call)


def run_dijkstra(inputs: LabInputs) -> LabRun:
    cost_fn = inputs.model.cost_fn(inputs.track.graph)

    def call(counters, tracer):
        return dijkstra(inputs.track.graph, inputs.source, inputs.target, cost_fn, counters, tracer)

    return traced("dijkstra", call)


def run_astar(inputs: LabInputs) -> LabRun:
    graph = inputs.track.graph
    cost_fn = inputs.model.cost_fn(graph)
    heuristic = make_astar_heuristic(inputs)

    def call(counters, tracer):
        return astar(graph, inputs.source, inputs.target, cost_fn, heuristic, counters, tracer)

    return traced("astar", call)


def run_knapsack(inputs: LabInputs) -> LabRun:
    def call(counters, tracer):
        return knapsack.dp_knapsack(inputs.items, inputs.budget, counters, tracer)

    return traced("dp_knapsack", call, {"items": inputs.items, "budget": inputs.budget})


def run_refuel(inputs: LabInputs) -> LabRun:
    fuel = inputs.rules.fuel

    def call(counters, tracer):
        return refuel.plan_refuel(
            inputs.stops,
            inputs.leg_fuel,
            fuel.max_fuel,
            inputs.start_fuel,
            fuel.stop_time,
            counters,
            tracer,
            max_purchase=fuel.max_purchase,
        )

    return traced("refuel", call, {"rows": len(inputs.stops), "columns": fuel.max_fuel + 1})


def run_greedy(inputs: LabInputs) -> LabRun:
    def call(counters, tracer):
        return knapsack.greedy_knapsack(inputs.items, inputs.budget, counters, tracer)

    return traced("greedy", call, {"items": inputs.items, "budget": inputs.budget})


def run_backtracking(inputs: LabInputs) -> LabRun:
    graph = inputs.track.graph
    settings = load_generator_settings()["placement"]
    constraints = placement_constraints(graph, inputs.source, settings, [], [])

    def call(counters, tracer):
        return place(graph, constraints, random.Random(inputs.seed), counters, tracer)

    return traced("backtracking", call)


def run_prim(inputs: LabInputs) -> LabRun:
    graph = inputs.track.graph
    vertices = list(graph.vertices)
    edges = list(graph.edges.values())

    def call(counters, tracer):
        return mst.prim(vertices, edges, counters, tracer)

    return traced("prim", call)


def run_heap(inputs: LabInputs) -> LabRun:
    def call(counters, tracer):
        heap = MinHeap(counters=counters, tracer=tracer)
        for value in inputs.heap_values:
            heap.push(value)

        popped = []
        while not heap.is_empty():
            popped.append(heap.pop())

        return popped

    return traced("heap", call, {"initial": [], "mode": "push"})


def run_sort(name: str) -> Callable[[LabInputs], LabRun]:
    sort_function = getattr(sorting, name)

    def run(inputs: LabInputs) -> LabRun:
        def call(counters, tracer):
            return sort_function(inputs.records, ChampionshipComparator(), counters, tracer)

        initial = list(inputs.records)
        if name == "heap_sort":
            return traced(name, call, {"initial": initial, "mode": "heapify", "records": initial})

        return traced(name, call, {"records": initial})

    return run


def run_top_k(inputs: LabInputs) -> LabRun:
    def call(counters, tracer):
        compare = ChampionshipComparator()
        return topk.top_k_sized_heap(inputs.records, inputs.top_k, compare, counters, tracer)

    data = {"initial": [], "mode": "push", "records": list(inputs.records), "k": inputs.top_k}
    return traced("top_k", call, data)


ALGORITHMS: dict[str, tuple[str, str, Callable[[LabInputs], LabRun]]] = {
    "bfs": ("BFS", "graph", run_bfs),
    "dfs": ("DFS", "graph", run_dfs),
    "dijkstra": ("Dijkstra", "graph", run_dijkstra),
    "astar": ("A*", "graph", run_astar),
    "compare": ("Dijkstra vs A*", "compare", run_dijkstra),
    "dp_knapsack": ("Knapsack DP", "table", run_knapsack),
    "refuel": ("Refuelling DP", "table", run_refuel),
    "greedy": ("Greedy pick", "list", run_greedy),
    "backtracking": ("Backtracking", "graph", run_backtracking),
    "prim": ("Prim MST", "graph", run_prim),
    "heap": ("Min-heap", "heap", run_heap),
    "merge_sort": ("Merge Sort", "bars", run_sort("merge_sort")),
    "quick_sort": ("Quick Sort", "bars", run_sort("quick_sort")),
    "heap_sort": ("Heap Sort", "heap", run_sort("heap_sort")),
    "top_k": ("Top-k", "heap", run_top_k),
}
"""Lab menu entries: key -> (title, view kind, runner)."""


def run_algorithm(key: str, inputs: LabInputs) -> list[LabRun]:
    """One run per pane; the side-by-side entry returns Dijkstra and A*."""
    if key == "compare":
        return [run_dijkstra(inputs), run_astar(inputs)]

    return [ALGORITHMS[key][2](inputs)]
