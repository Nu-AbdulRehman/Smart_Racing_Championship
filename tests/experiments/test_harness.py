import csv
import gc
import json

from experiments.harness import (
    TIMED_RUNS,
    Case,
    measure,
    read_rows,
    summarize,
    timed_runs,
    write_csv,
)


def count_items(data: list, counters=None) -> int:
    if counters is not None:
        counters.add("visit", len(data))

    return len(data)


def test_measure_returns_one_row_per_timed_run():
    case = Case("exp5", "count", n=10, m_or_k=0, input_kind="random", seed=3)

    rows = measure(case, count_items, lambda: list(range(10)))

    assert len(rows) == TIMED_RUNS
    assert [row["run_index"] for row in rows] == list(range(TIMED_RUNS))
    assert json.loads(rows[0]["counters"]) == {"visit": 10}


def test_rows_carry_case_seed_and_environment():
    case = Case("exp5", "count", n=10, m_or_k=0, input_kind="random", seed=3)

    row = measure(case, count_items, lambda: [1])[0]

    for key in ("experiment", "seed", "includes_init", "ns", "python_version", "cpu", "os"):
        assert key in row


def test_warmup_and_fresh_input_per_run():
    built = []

    def make_input() -> list:
        built.append(1)
        return []

    times = timed_runs(count_items, make_input, warmup=1, runs=7)

    assert len(times) == 7
    assert len(built) == 8


def test_gc_restored_after_timing():
    timed_runs(count_items, list, runs=2)

    assert gc.isenabled()


def test_summarize():
    summary = summarize([{"ns": 10}, {"ns": 20}, {"ns": 30}])

    assert summary == {"mean": 20, "median": 20, "stdev": 10.0}


def test_write_csv_round_trip(tmp_path):
    case = Case("exp5", "count", n=3, m_or_k=0, input_kind="random", seed=1)
    rows = measure(case, count_items, lambda: [1, 2, 3])

    path = write_csv(rows, tmp_path / "raw" / "exp5.csv")

    with path.open(encoding="utf-8") as file:
        read_back = list(csv.DictReader(file))

    assert len(read_back) == TIMED_RUNS
    assert read_back[0]["seed"] == "1"

    typed = read_rows(path)
    assert typed[0]["seed"] == 1
    assert typed[0]["includes_init"] is False
    assert summarize(typed)["mean"] == summarize(rows)["mean"]
