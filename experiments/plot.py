"""Experiment charts: median time or counter against size, with a theoretical overlay.
Charts use one neutral tone per series plus line style, so colour is never the only cue."""

import json
import math
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

LINE_STYLES = ("-", "--", ":", "-.")
GREYS = ("#1E1F22", "#6B6E73", "#A7A9AB", "#4A4D55")
ACCENT = "#E5402A"


def median_by(rows: list[dict], algorithm: str, kind: str, k: int, value: str) -> dict[int, float]:
    values_by_n: dict[int, list[float]] = {}
    for row in rows:
        is_match = row["algorithm"] == algorithm and row["input_kind"] == kind
        if not is_match or row["m_or_k"] != k:
            continue

        if value == "ns":
            amount = row["ns"] / 1e6
        else:
            amount = json.loads(row["counters"]).get(value, 0)

        values_by_n.setdefault(row["n"], []).append(amount)

    medians = {}
    for n, amounts in values_by_n.items():
        medians[n] = statistics.median(amounts)

    return medians


def draw_series(axes, series: dict[str, dict[int, float]]) -> None:
    for index, (label, points) in enumerate(series.items()):
        sizes = list(points.keys())
        style = LINE_STYLES[index % len(LINE_STYLES)]
        colour = GREYS[index % len(GREYS)]
        axes.plot(sizes, list(points.values()), style, color=colour, marker="o", label=label)


def save_chart(series: dict, path: Path, title: str, y_label: str, overlay=None) -> Path:
    figure, axes = plt.subplots(figsize=(7, 4.5))
    draw_series(axes, series)

    if overlay is not None:
        sizes = list(overlay.keys())
        axes.plot(sizes, list(overlay.values()), ":", color=ACCENT, label="n log2 n")

    axes.set_xscale("log")
    axes.set_yscale("log")
    axes.set_xlabel("n (records)")
    axes.set_ylabel(y_label)
    axes.set_title(title)
    axes.grid(True, which="major", alpha=0.3)
    axes.legend()

    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=120, bbox_inches="tight")
    plt.close(figure)

    return path


def exp5_charts(rows: list[dict], charts_dir: Path) -> None:
    sorts = ("merge_sort", "quick_sort", "heap_sort")

    time_series = {}
    for algorithm in sorts:
        time_series[algorithm] = median_by(rows, algorithm, "random", 0, "ns")
    save_chart(time_series, charts_dir / "exp5_sort_time.png", "Sorts, random input", "median ms")

    compare_series = {}
    for algorithm in sorts:
        compare_series[algorithm] = median_by(rows, algorithm, "random", 0, "compare")
    sizes = list(compare_series["merge_sort"].keys())
    overlay = {n: n * math.log2(n) for n in sizes}
    save_chart(
        compare_series, charts_dir / "exp5_sort_compares.png", "Comparisons", "count", overlay
    )

    kind_series = {}
    for kind in ("random", "sorted", "reverse", "duplicates"):
        kind_series[f"quick_sort {kind}"] = median_by(rows, "quick_sort", kind, 0, "ns")
    save_chart(kind_series, charts_dir / "exp5_quick_kinds.png", "Quick Sort by input", "median ms")

    top_series = {"merge_sort (full)": time_series["merge_sort"]}
    for algorithm in ("top_k_sized_heap", "top_k_heapify"):
        top_series[f"{algorithm} k=10"] = median_by(rows, algorithm, "random", 10, "ns")
    save_chart(top_series, charts_dir / "exp5_topk_k10.png", "Top-10 vs full sort", "median ms")
