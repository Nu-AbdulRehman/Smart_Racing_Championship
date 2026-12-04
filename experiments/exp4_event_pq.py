"""Experiment 4: the race event priority queue under growing load, cancellation and ties.
Insertion and extraction are timed separately. Run: python -m experiments.exp4_event_pq [--quick]"""

import argparse
import json
import math

from experiments.gen_inputs import race_events
from experiments.harness import RAW_RESULTS_DIR, Case, measure, summarize, write_csv
from srace.algorithms.heap import MinHeap
from srace.core.effects import EffectResolver
from srace.core.graph import Edge, Graph, Vertex
from srace.core.rules import load_rules
from srace.engine.bus import EventBus
from srace.engine.scheduler import EventScheduler

HEAP_SIZES = (100, 1000, 10000, 100000)
QUICK_HEAP_SIZES = (100, 1000)
SCHEDULER_SIZES = (100, 1000, 10000)
QUICK_SCHEDULER_SIZES = (100,)

CANCEL_FRACTIONS = (0.0, 0.25, 0.5)
# The largest size runs only these mixes, to keep the full run near a minute.
LARGEST_SIZE_MIXES = ((0.0, False), (0.5, False))

SCHEDULER_ROADS = 50
SEED_BASE = 4000
CHARTS_DIR = RAW_RESULTS_DIR.parent / "charts"
RULES = load_rules()


def event_key(event: dict) -> tuple:
    return (event["trigger_time"], event["priority"], event["event_id"])


def run_heap(events: list[dict], counters=None) -> list[tuple]:
    """Push every event, cancel the flagged ones, then pop the rest in order."""
    heap = MinHeap(key=event_key, counters=counters)

    handles = []
    for event in events:
        handles.append(heap.push(event))

    for event, handle in zip(events, handles, strict=True):
        if event["cancelled"]:
            heap.cancel(handle)

    popped = []
    while not heap.is_empty():
        popped.append(event_key(heap.pop()))

    return popped


def run_push(events: list[dict], counters=None) -> MinHeap:
    """Insertion phase: push every event into a fresh, empty heap."""
    heap = MinHeap(key=event_key, counters=counters)

    for event in events:
        heap.push(event)

    return heap


def run_pop(heap: MinHeap, counters=None) -> int:
    """Extraction phase: pop until empty; cancelled entries are thrown away on the way."""
    if counters is not None:
        heap.counters = counters
        heap.is_instrumented = True

    popped = 0
    while not heap.is_empty():
        heap.pop()
        popped += 1

    return popped


def fixed_input(events: list[dict]):
    """The push run never changes its input, so every run can share one list."""

    def same_input() -> list[dict]:
        return events

    return same_input


def filled_heap_input(events: list[dict]):
    """A fresh heap per run with every event pushed and the flagged ones cancelled.
    It is built before the timer starts, so only the pops are timed."""

    def fresh_heap() -> MinHeap:
        heap = MinHeap(key=event_key)

        handles = []
        for event in events:
            handles.append(heap.push(event))

        for event, handle in zip(events, handles, strict=True):
            if event["cancelled"]:
                heap.cancel(handle)

        return heap

    return fresh_heap


def line_graph(road_count: int) -> Graph:
    graph = Graph()

    for vertex_id in range(road_count + 1):
        graph.add_vertex(Vertex(vertex_id, vertex_id * 100.0, 0.0))

    for edge_id in range(road_count):
        graph.add_edge(Edge(edge_id, edge_id, edge_id + 1, 100.0, 10.0, 3))

    return graph


def scheduler_input(events: list[dict]):
    """Every event becomes an oil spill, which also queues its own expiry."""
    script = []
    for event in events:
        entry = {"time": event["trigger_time"], "kind": "oil_spill", "action": "start"}
        entry["target"] = event["event_id"] % SCHEDULER_ROADS
        script.append(entry)

    def fresh_input() -> tuple:
        resolver = EffectResolver(line_graph(SCHEDULER_ROADS))
        return script, events, resolver

    return fresh_input


def run_scheduler(data: tuple, counters=None) -> int:
    script, events, resolver = data
    scheduler = EventScheduler(RULES, resolver, EventBus(), counters=counters)
    event_ids = scheduler.schedule_script(script)

    for event, event_id in zip(events, event_ids, strict=True):
        if event["cancelled"]:
            scheduler.cancel(event_id)

    return len(scheduler.process_due(math.inf).applied)


def mixes_for(n: int, largest: int) -> list[tuple[float, bool]]:
    if n == largest:
        return list(LARGEST_SIZE_MIXES)

    mixes = []
    for fraction in CANCEL_FRACTIONS:
        for is_tie_heavy in (False, True):
            mixes.append((fraction, is_tie_heavy))

    return mixes


def input_kind(fraction: float, is_tie_heavy: bool) -> str:
    ties = "ties" if is_tie_heavy else "spread"
    return f"cancel{int(fraction * 100)}_{ties}"


def seed_for(n: int, fraction: float, is_tie_heavy: bool) -> int:
    return SEED_BASE + n + int(fraction * 100) * 7 + int(is_tie_heavy)


def timing_rows(heap_sizes: tuple, scheduler_sizes: tuple) -> list[dict]:
    rows = []

    for n in heap_sizes:
        for fraction, is_tie_heavy in mixes_for(n, heap_sizes[-1]):
            seed = seed_for(n, fraction, is_tie_heavy)
            events = race_events(n, fraction, is_tie_heavy, seed)
            kind = input_kind(fraction, is_tie_heavy)

            case = Case("exp4", "heap_push", n, n, kind, seed)
            rows.extend(measure(case, run_push, fixed_input(events)))

            case = Case("exp4", "heap_pop", n, n, kind, seed)
            rows.extend(measure(case, run_pop, filled_heap_input(events)))

            if n in scheduler_sizes:
                case = Case("exp4", "event_scheduler", n, 2 * n, kind, seed)
                rows.extend(measure(case, run_scheduler, scheduler_input(events)))

    return rows


def order_rows(heap_sizes: tuple) -> list[dict]:
    """Popped order against sorting the live events by (time, priority, sequence)."""
    rows = []

    for n in heap_sizes:
        for fraction, is_tie_heavy in mixes_for(n, heap_sizes[-1]):
            events = race_events(n, fraction, is_tie_heavy, seed_for(n, fraction, is_tie_heavy))

            live_keys = []
            for event in events:
                if not event["cancelled"]:
                    live_keys.append(event_key(event))

            popped = run_heap(events)
            kind = input_kind(fraction, is_tie_heavy)
            row = {"n": n, "input": kind, "popped": len(popped), "cancelled": n - len(live_keys)}
            row["order_matches_sort"] = popped == sorted(live_keys)
            rows.append(row)

    return rows


def operation_count(counts: dict) -> int:
    """Pushes for the push phase, live pops for the pop phase, both for the scheduler,
    where every event also pushes its expiry."""
    return counts.get("heap_push", 0) + counts.get("heap_pop", 0)


def summary_table(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        key = (row["algorithm"], row["input_kind"], row["n"])
        groups.setdefault(key, []).append(row)

    table = []
    for (algorithm, kind, n), group in groups.items():
        counts = json.loads(group[0]["counters"])
        operations = operation_count(counts)
        stats = summarize(group)
        median = stats["median"]

        table.append(
            {
                "algorithm": algorithm,
                "input": kind,
                "n": n,
                "operations": operations,
                "median_ns": int(median),
                "mean_ns": int(stats["mean"]),
                "stdev_ns": int(stats["stdev"]),
                "ns_per_op": round(median / operations, 1),
                "compares_per_op": round(counts.get("compare", 0) / operations, 2),
                "swaps_per_op": round(counts.get("swap", 0) / operations, 2),
                "log2_n": round(math.log2(n), 2),
            }
        )

    return table


def plot(table: list[dict], path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot

    figure, (left, right) = pyplot.subplots(1, 2, figsize=(11, 4.2))

    styles = (("heap_push", "-o"), ("heap_pop", "-^"), ("event_scheduler", "--s"))
    for algorithm, style in styles:
        for kind in ("cancel0_spread", "cancel50_spread", "cancel0_ties"):
            points = [
                row for row in table if row["algorithm"] == algorithm and row["input"] == kind
            ]
            if not points:
                continue

            sizes = [row["n"] for row in points]
            label = f"{algorithm} {kind}"
            left.semilogx(sizes, [row["compares_per_op"] for row in points], style, label=label)
            right.semilogx(sizes, [row["ns_per_op"] for row in points], style, label=label)

    reference_sizes = sorted({row["n"] for row in table})
    left.semilogx(reference_sizes, [math.log2(n) for n in reference_sizes], ":k", label="log2 n")

    left.set(xlabel="events n", ylabel="compares per operation", title="Work per operation ~ log n")
    right.set(xlabel="events n", ylabel="ns per operation", title="Time per operation")
    left.legend(fontsize=7)
    right.legend(fontsize=7)

    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=130)


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 4: event priority queue.")
    parser.add_argument("--quick", action="store_true", help="small sizes only")
    args = parser.parse_args()

    heap_sizes = QUICK_HEAP_SIZES if args.quick else HEAP_SIZES
    scheduler_sizes = QUICK_SCHEDULER_SIZES if args.quick else SCHEDULER_SIZES

    rows = timing_rows(heap_sizes, scheduler_sizes)
    write_csv(rows, RAW_RESULTS_DIR / "exp4_event_pq.csv")

    table = summary_table(rows)
    write_csv(table, RAW_RESULTS_DIR / "exp4_summary.csv")
    write_csv(order_rows(heap_sizes), RAW_RESULTS_DIR / "exp4_order.csv")

    plot(table, CHARTS_DIR / "exp4_event_pq.png")
    for row in table:
        print(row)


if __name__ == "__main__":
    main()
