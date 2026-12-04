"""Shared benchmark harness: warm-up, timed runs with gc off, counters from a separate run.
Every CSV row carries the case, the seed and the machine it ran on."""

import csv
import gc
import json
import platform
import statistics
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from srace.core.instrumentation import Counters

WARMUP_RUNS = 1
TIMED_RUNS = 7
RAW_RESULTS_DIR = Path(__file__).resolve().parent / "results" / "raw"
WHOLE_NUMBER_COLUMNS = ("n", "m_or_k", "seed", "run_index", "ns")


@dataclass(slots=True)
class Case:
    experiment: str
    algorithm: str
    n: int
    m_or_k: int
    input_kind: str
    seed: int
    includes_init: bool = False


def environment() -> dict[str, str]:
    return {
        "python_version": platform.python_version(),
        "cpu": platform.processor() or platform.machine(),
        "os": platform.platform(),
    }


def time_once(function: Callable, data: Any) -> int:
    start = time.perf_counter_ns()
    function(data)
    return time.perf_counter_ns() - start


def timed_runs(
    function: Callable, make_input: Callable, warmup: int = WARMUP_RUNS, runs: int = TIMED_RUNS
) -> list[int]:
    """Time `function` on a fresh input per run; building the input is never timed.
    The garbage collector is off during the runs and restored afterwards."""
    for _ in range(warmup):
        function(make_input())

    gc.collect()
    was_enabled = gc.isenabled()
    gc.disable()

    times = []
    try:
        for _ in range(runs):
            data = make_input()
            times.append(time_once(function, data))
    finally:
        if was_enabled:
            gc.enable()

    return times


def count_run(function: Callable, make_input: Callable) -> dict[str, int]:
    counters = Counters()
    function(make_input(), counters=counters)

    return counters.snapshot()


def measure(case: Case, function: Callable, make_input: Callable) -> list[dict]:
    """Run one case and return one CSV row per timed run.
    `function(data)` is timed; `function(data, counters=...)` is called once, untimed."""
    times = timed_runs(function, make_input)
    counts = json.dumps(count_run(function, make_input), sort_keys=True)
    machine = environment()

    rows = []
    for run_index, ns in enumerate(times):
        row = asdict(case)
        row.update({"run_index": run_index, "ns": ns, "counters": counts})
        row.update(machine)
        rows.append(row)

    return rows


def read_rows(path: Path) -> list[dict]:
    """Raw rows from a CSV written by measure, with the number columns turned back into ints."""
    rows = []

    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            for column in WHOLE_NUMBER_COLUMNS:
                row[column] = int(row[column])
            row["includes_init"] = row["includes_init"] == "True"
            rows.append(row)

    return rows


def summarize(rows: list[dict]) -> dict[str, float]:
    times = [row["ns"] for row in rows]
    spread = statistics.stdev(times) if len(times) > 1 else 0.0

    return {"mean": statistics.mean(times), "median": statistics.median(times), "stdev": spread}


def write_csv(rows: list[dict], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    return path
