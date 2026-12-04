"""Experiment 5: the three sorts and both top-k variants on seeded championship standings.
Run with `python -m experiments.exp5_sorting [--quick] [--out DIR]`."""

import argparse
import sys
from collections.abc import Callable
from pathlib import Path

from experiments import plot
from experiments.gen_inputs import STANDING_KINDS, save_inputs, standings
from experiments.harness import Case, measure, summarize, write_csv
from srace.algorithms.sorting import heap_sort, merge_sort, quick_sort
from srace.algorithms.topk import top_k_heapify, top_k_sized_heap
from srace.core.comparator import ChampionshipComparator

FULL_SIZES = (10, 100, 1000, 10000, 100000)
QUICK_SIZES = (10, 100, 500)
SEED = 5
RESULTS_DIR = Path(__file__).resolve().parent / "results"

SORTS = {"merge_sort": merge_sort, "quick_sort": quick_sort, "heap_sort": heap_sort}
TOP_K = {"top_k_sized_heap": top_k_sized_heap, "top_k_heapify": top_k_heapify}


def k_values(n: int) -> list[int]:
    values = []
    for k in (1, 10, n // 2, n - 1):
        if 1 <= k <= n and k not in values:
            values.append(k)

    return values


def sort_runner(sort: Callable) -> Callable:
    # A fresh comparator per call, so its own call count never leaks between runs.
    def run(records: list, counters=None) -> list:
        return sort(records, ChampionshipComparator(), counters=counters)

    return run


def top_k_runner(top_k: Callable, k: int) -> Callable:
    def run(records: list, counters=None) -> list:
        return top_k(records, k, ChampionshipComparator(), counters=counters)

    return run


def check_rankings_agree(records: list) -> None:
    expected = merge_sort(records, ChampionshipComparator())

    for sort in SORTS.values():
        assert sort(records, ChampionshipComparator()) == expected

    for k in k_values(len(records)):
        for top_k in TOP_K.values():
            assert top_k(records, k, ChampionshipComparator()) == expected[:k]


def measure_inputs(n: int, kind: str) -> list[dict]:
    records = standings(n, kind, SEED)
    check_rankings_agree(records)

    def make_input() -> list:
        return list(records)

    rows = []
    for name, sort in SORTS.items():
        case = Case("exp5", name, n, 0, kind, SEED)
        rows.extend(measure(case, sort_runner(sort), make_input))

    for k in k_values(n):
        for name, top_k in TOP_K.items():
            case = Case("exp5", name, n, k, kind, SEED)
            rows.extend(measure(case, top_k_runner(top_k, k), make_input))

    return rows


def run(sizes: tuple[int, ...], out_dir: Path) -> list[dict]:
    rows = []
    for n in sizes:
        for kind in STANDING_KINDS:
            rows.extend(measure_inputs(n, kind))
            print(f"n={n} kind={kind} done", flush=True)

    write_csv(rows, out_dir / "raw" / "exp5_sorting.csv")
    inputs = {"generator": "gen_inputs.standings", "seed": SEED, "sizes": list(sizes)}
    inputs["kinds"] = list(STANDING_KINDS)
    save_inputs(inputs, out_dir / "raw" / "exp5_inputs.json")

    plot.exp5_charts(rows, out_dir / "charts")

    return rows


def summary_table(rows: list[dict]) -> str:
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        group_key = (row["algorithm"], row["n"], row["m_or_k"], row["input_kind"])
        groups.setdefault(group_key, []).append(row)

    header = "| algorithm | n | k | input | median ms | mean ms | stdev ms | counters |"
    lines = [header, "|---" * 8 + "|"]
    for group_key, group in groups.items():
        stats = summarize(group)
        algorithm, n, k, kind = group_key
        median_ms = stats["median"] / 1e6
        mean_ms = stats["mean"] / 1e6
        stdev_ms = stats["stdev"] / 1e6
        cells = f"| {median_ms:.3f} | {mean_ms:.3f} | {stdev_ms:.3f} | {group[0]['counters']} |"
        lines.append(f"| {algorithm} | {n} | {k} | {kind} " + cells)

    return "\n".join(lines)


def main(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(description="Experiment 5: sorting and top-k")
    parser.add_argument("--quick", action="store_true", help="small sizes only")
    parser.add_argument("--out", type=Path, default=RESULTS_DIR)
    args = parser.parse_args(argv)

    sizes = QUICK_SIZES if args.quick else FULL_SIZES
    rows = run(sizes, args.out)

    print(summary_table(rows))


if __name__ == "__main__":
    main(sys.argv[1:])
