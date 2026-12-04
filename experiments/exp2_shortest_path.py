"""Experiment 2: Dijkstra vs A* on grids, geometric graphs and the four circuits.
Run: python -m experiments.exp2_shortest_path [--quick]"""

import argparse
import json
import math
import random
from dataclasses import dataclass
from pathlib import Path

from experiments.exp1_traversal import write_dicts
from experiments.gen_inputs import geometric_graph, grid_graph
from experiments.graph_build import graph_from_data
from experiments.harness import RAW_RESULTS_DIR, Case, measure, summarize, write_csv
from srace.algorithms.shortest_path import CostFn, astar, dijkstra, make_heuristic
from srace.core.cost import astar_ratio, load_presets, reference_from_dict, reference_values
from srace.core.graph import Graph
from srace.core.rules import load_rules
from srace.core.track_io import load_track

GRID_SIDES = (10, 20, 32, 50, 71, 100)
GEOMETRIC_SIZES = (100, 400, 1000, 2500, 5000, 10000)
QUICK_GRID_SIDES = (10, 20)
QUICK_GEOMETRIC_SIZES = (100, 400)
CIRCUITS = ("harbor", "mountain", "city", "generated")
QUERY_COUNT = 20
SEED_BASE = 2000
TRACKS_DIR = Path(__file__).resolve().parents[1] / "data" / "tracks"
CHARTS_DIR = RAW_RESULTS_DIR.parent / "charts"


@dataclass(slots=True)
class Workload:
    """One graph, its balanced-preset cost, the A* ratio k and the seeded queries."""

    kind: str
    seed: int
    graph: Graph
    cost_fn: CostFn
    k: float
    queries: list[tuple[int, int]]


def make_workload(kind: str, seed: int, graph: Graph, reference=None) -> Workload:
    book = load_presets()
    if reference is None:
        reference = reference_values(graph, book.terms)

    model = book.model("balanced", reference, load_rules().fuel.difficulty_factor)
    rng = random.Random(seed)
    vertex_ids = list(graph.vertices)

    queries = []
    for _ in range(QUERY_COUNT):
        queries.append((rng.choice(vertex_ids), rng.choice(vertex_ids)))

    return Workload(kind, seed, graph, model.cost_fn(graph), astar_ratio(graph, model), queries)


def workloads(grid_sides: tuple, geometric_sizes: tuple) -> list[Workload]:
    loads = []

    for side in grid_sides:
        seed = SEED_BASE + side
        loads.append(make_workload("grid", seed, graph_from_data(grid_graph(side, side, seed))))

    for n in geometric_sizes:
        seed = SEED_BASE + n
        data = geometric_graph(n, 4, seed)
        loads.append(make_workload("geometric", seed, graph_from_data(data)))

    for name in CIRCUITS:
        track = load_track(TRACKS_DIR / f"circuit_{name}.json")
        reference = reference_from_dict(track.reference)
        loads.append(make_workload(f"circuit_{name}", SEED_BASE, track.graph, reference))

    return loads


def run_dijkstra(load: Workload, counters=None) -> float:
    total = 0.0

    for source, target in load.queries:
        total += finite(dijkstra(load.graph, source, target, load.cost_fn, counters).cost)

    return total


def run_astar(load: Workload, counters=None) -> float:
    total = 0.0

    for source, target in load.queries:
        heuristic = make_heuristic(load.graph, target, load.k)
        result = astar(load.graph, source, target, load.cost_fn, heuristic, counters)
        total += finite(result.cost)

    return total


def finite(cost: float) -> float:
    return cost if math.isfinite(cost) else 0.0


ALGORITHMS = {"dijkstra": run_dijkstra, "astar": run_astar}


def timing_rows(loads: list[Workload]) -> list[dict]:
    rows = []

    for load in loads:
        size = load.graph.vertex_count()
        for name, function in ALGORITHMS.items():
            case = Case("exp2", name, size, load.graph.edge_count(), load.kind, load.seed)
            rows.extend(measure(case, function, make_reuser(load)))

    return rows


def make_reuser(load: Workload):
    def same_load() -> Workload:
        return load

    return same_load


def classify(plain_expanded: int, guided_expanded: int) -> str:
    if guided_expanded < plain_expanded:
        return "fewer"

    if guided_expanded == plain_expanded:
        return "equal"

    return "more"


def query_rows(loads: list[Workload]) -> list[dict]:
    """Untimed per-query comparison: equal costs and how many vertices each one expands."""
    rows = []

    for load in loads:
        for index, (source, target) in enumerate(load.queries):
            plain = dijkstra(load.graph, source, target, load.cost_fn)
            heuristic = make_heuristic(load.graph, target, load.k)
            guided = astar(load.graph, source, target, load.cost_fn, heuristic)
            rows.append(query_row(load, index, plain, guided))

    return rows


def query_row(load: Workload, index: int, plain, guided) -> dict:
    is_same_cost = plain.cost == guided.cost or abs(plain.cost - guided.cost) < 1e-9

    return {
        "input": load.kind,
        "V": load.graph.vertex_count(),
        "query": index,
        "k": round(load.k, 6),
        "dijkstra_cost": round(plain.cost, 6),
        "astar_cost": round(guided.cost, 6),
        "costs_equal": is_same_cost,
        "dijkstra_expanded": plain.expanded,
        "astar_expanded": guided.expanded,
        "dijkstra_relaxed": plain.relaxed,
        "astar_relaxed": guided.relaxed,
        "dijkstra_heap_ops": plain.heap_ops,
        "astar_heap_ops": guided.heap_ops,
        "astar_vs_dijkstra": classify(plain.expanded, guided.expanded),
    }


def summary_table(rows: list[dict]) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        groups.setdefault(
            (row["algorithm"], row["input_kind"], row["n"], row["m_or_k"]), []
        ).append(row)

    table = []
    for (algorithm, kind, n, m), group in groups.items():
        counts = json.loads(group[0]["counters"])
        stats = summarize(group)
        table.append(
            {
                "algorithm": algorithm,
                "input": kind,
                "V": n,
                "E": m,
                "median_ns_per_query": int(stats["median"] / QUERY_COUNT),
                "mean_ns_per_query": int(stats["mean"] / QUERY_COUNT),
                "stdev_ns_per_query": int(stats["stdev"] / QUERY_COUNT),
                "expanded": counts.get("visit", 0),
                "relaxed": counts.get("relax", 0),
                "heap_ops": counts.get("heap_push", 0) + counts.get("heap_pop", 0),
            }
        )

    return table


def plot(table: list[dict], queries: list[dict], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot

    figure, (left, right) = pyplot.subplots(1, 2, figsize=(11, 4.2))
    for kind in ("grid", "geometric"):
        for algorithm in ALGORITHMS:
            plot_family(left, table, kind, algorithm)

    left.set(xlabel="V", ylabel="median time per query (ms)", title="Time per query")
    left.legend(fontsize=7)
    plot_expansions(right, queries)

    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=130)


def plot_family(axis, table: list[dict], kind: str, algorithm: str) -> None:
    sizes = []
    times = []

    for row in table:
        if row["input"] == kind and row["algorithm"] == algorithm:
            sizes.append(row["V"])
            times.append(row["median_ns_per_query"] / 1e6)

    style = "-o" if algorithm == "dijkstra" else "--s"
    axis.loglog(sizes, times, style, label=f"{algorithm} on {kind}")


def plot_expansions(axis, queries: list[dict]) -> None:
    plain = []
    guided = []

    for row in queries:
        plain.append(row["dijkstra_expanded"])
        guided.append(row["astar_expanded"])

    largest = max(plain + guided + [1])
    axis.loglog(plain, guided, "o", markersize=3, alpha=0.6)
    axis.loglog([1, largest], [1, largest], "k:", linewidth=1)
    axis.set(
        xlabel="Dijkstra expanded", ylabel="A* expanded", title="Below the line: A* expands fewer"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 2: Dijkstra vs A*.")
    parser.add_argument("--quick", action="store_true", help="small sizes only")
    args = parser.parse_args()

    if args.quick:
        loads = workloads(QUICK_GRID_SIDES, QUICK_GEOMETRIC_SIZES)
    else:
        loads = workloads(GRID_SIDES, GEOMETRIC_SIZES)

    rows = timing_rows(loads)
    write_csv(rows, RAW_RESULTS_DIR / "exp2_shortest_path.csv")
    table = summary_table(rows)
    write_dicts(table, RAW_RESULTS_DIR / "exp2_summary.csv")

    queries = query_rows(loads)
    write_dicts(queries, RAW_RESULTS_DIR / "exp2_queries.csv")
    plot(table, queries, CHARTS_DIR / "exp2_shortest_path.png")


if __name__ == "__main__":
    main()
