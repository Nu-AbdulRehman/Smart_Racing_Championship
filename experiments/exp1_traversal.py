"""Experiment 1: BFS and DFS time and work as V grows, at average degree 2, 4 and 8.
Run: python -m experiments.exp1_traversal [--quick]"""

import argparse
import csv
import json
from pathlib import Path

from experiments.gen_inputs import geometric_graph
from experiments.graph_build import graph_from_data
from experiments.harness import RAW_RESULTS_DIR, Case, measure, summarize, write_csv
from srace.algorithms.traversal import bfs, components, dfs, find_cycle
from srace.core.graph import Graph

SIZES = (100, 300, 1000, 3000, 10000, 20000)
QUICK_SIZES = (100, 300)
DEGREES = (2, 4, 8)
SEED_BASE = 1000
CHECK_LIMIT = 1000
CHARTS_DIR = RAW_RESULTS_DIR.parent / "charts"


def run_bfs(graph: Graph, counters=None):
    return bfs(graph, 0, counters=counters)


def run_dfs(graph: Graph, counters=None):
    return dfs(graph, 0, counters=counters)


ALGORITHMS = {"bfs": run_bfs, "dfs": run_dfs}


def seed_for(n: int, degree: int) -> int:
    return SEED_BASE + n * 10 + degree


def timing_rows(sizes: tuple, degrees: tuple) -> list[dict]:
    rows = []

    for n in sizes:
        for degree in degrees:
            seed = seed_for(n, degree)
            graph = graph_from_data(geometric_graph(n, degree, seed))

            for name, function in ALGORITHMS.items():
                case = Case("exp1", name, n, graph.edge_count(), f"geometric_deg{degree}", seed)
                rows.extend(measure(case, function, make_reuser(graph)))

    return rows


def make_reuser(graph: Graph):
    """Neither search changes the graph, so every run can share one copy."""

    def same_graph() -> Graph:
        return graph

    return same_graph


def unit_oracle(graph: Graph) -> dict[int, int]:
    """Bellman-Ford with unit weights, stopping once a round changes nothing."""
    distance = {0: 0}
    is_changed = True

    while is_changed:
        is_changed = False
        for vertex in list(distance):
            for _edge, other in graph.neighbors(vertex):
                if other not in distance or distance[vertex] + 1 < distance[other]:
                    distance[other] = distance[vertex] + 1
                    is_changed = True

    return distance


def check_rows(sizes: tuple, degrees: tuple) -> list[dict]:
    """Correctness on the smaller inputs: BFS edge counts, components and the cycle test."""
    rows = []

    for n in sizes:
        if n > CHECK_LIMIT:
            continue

        for degree in degrees:
            graph = graph_from_data(geometric_graph(n, degree, seed_for(n, degree)))
            group_count = len(components(graph))
            has_cycle = graph.edge_count() > graph.vertex_count() - group_count

            rows.append(
                {
                    "n": n,
                    "degree": degree,
                    "bfs_matches_oracle": bfs(graph, 0).dist_edges == unit_oracle(graph),
                    "components": group_count,
                    "dfs_reaches_all": len(dfs(graph, 0).order) == n,
                    "cycle_found_matches": (find_cycle(graph) is not None) == has_cycle,
                }
            )

    return rows


def summary_table(rows: list[dict]) -> list[dict]:
    """Median, mean and stdev ns per (algorithm, input) with ns per (V+E) element."""
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        key = (row["algorithm"], row["input_kind"], row["n"], row["m_or_k"])
        groups.setdefault(key, []).append(row)

    table = []
    for (algorithm, kind, n, m), group in groups.items():
        stats = summarize(group)
        median = stats["median"]
        counts = json.loads(group[0]["counters"])
        table.append(
            {
                "algorithm": algorithm,
                "input": kind,
                "V": n,
                "E": m,
                "median_ns": int(median),
                "mean_ns": int(stats["mean"]),
                "stdev_ns": int(stats["stdev"]),
                "ns_per_element": round(median / (n + m), 1),
                "visited": counts.get("visit", 0),
                "edges_examined": counts.get("edges_examined", 0),
            }
        )

    return table


def write_dicts(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def series(table: list[dict], algorithm: str, degree: int) -> list[dict]:
    points = []

    for row in table:
        if row["algorithm"] == algorithm and row["input"] == f"geometric_deg{degree}":
            points.append(row)

    return points


def plot(table: list[dict], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot

    figure, (left, right) = pyplot.subplots(1, 2, figsize=(11, 4.2))
    for algorithm in ALGORITHMS:
        for degree in DEGREES:
            points = series(table, algorithm, degree)
            sizes = []
            times = []
            per_element = []
            for row in points:
                sizes.append(row["V"] + row["E"])
                times.append(row["median_ns"] / 1e6)
                per_element.append(row["ns_per_element"])

            style = "-o" if algorithm == "bfs" else "--s"
            label = f"{algorithm.upper()} deg {degree}"
            left.loglog(sizes, times, style, label=label)
            right.semilogx(sizes, per_element, style, label=label)

    left.set(xlabel="V + E", ylabel="median time (ms)", title="Time grows linearly in V + E")
    right.set(xlabel="V + E", ylabel="ns per (V + E)", title="Time per element (flat = linear)")
    left.legend(fontsize=7)

    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=130)


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 1: BFS and DFS scaling.")
    parser.add_argument("--quick", action="store_true", help="small sizes only")
    args = parser.parse_args()
    sizes = QUICK_SIZES if args.quick else SIZES

    rows = timing_rows(sizes, DEGREES)
    write_csv(rows, RAW_RESULTS_DIR / "exp1_traversal.csv")
    table = summary_table(rows)
    write_dicts(table, RAW_RESULTS_DIR / "exp1_summary.csv")
    write_dicts(check_rows(sizes, DEGREES), RAW_RESULTS_DIR / "exp1_checks.csv")
    plot(table, CHARTS_DIR / "exp1_traversal.png")

    for row in table:
        print(row)


if __name__ == "__main__":
    main()
