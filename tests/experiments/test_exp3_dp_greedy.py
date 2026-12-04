from experiments.exp3_dp_greedy import (
    brute_force_rows,
    counterexample_rows,
    knapsack_timing_rows,
    quality_rows,
    refuel_timing_rows,
    summary_table,
)
from experiments.harness import TIMED_RUNS


def test_timing_rows_cover_both_methods_and_budgets():
    rows = knapsack_timing_rows((5,), (50, 100))

    assert len(rows) == 2 * 2 * TIMED_RUNS
    for row in summary_table(rows):
        if row["algorithm"] == "dp_knapsack":
            # Row 0 is the empty base case, so only n rows are filled.
            assert row["dp_cells"] == 5 * (row["budget_or_capacity"] + 1)
            assert row["dp_states"] == 6 * (row["budget_or_capacity"] + 1)


def test_greedy_never_beats_dp():
    for row in quality_rows((5, 10), (50, 500)):
        assert row["greedy_benefit"] <= row["dp_benefit"]


def test_dp_matches_brute_force():
    for row in brute_force_rows((5, 8)):
        assert row["matches"]


def test_counterexamples_show_greedy_losing():
    rows = counterexample_rows()

    assert len(rows) == 3
    assert rows[0]["case"] == "specification_example"
    assert (rows[0]["greedy_benefit"], rows[0]["dp_benefit"]) == (30, 48)
    for row in rows:
        assert row["greedy_benefit"] < row["dp_benefit"]


def test_finer_fuel_unit_grows_the_state_space_tenfold():
    table = summary_table(refuel_timing_rows((5,)))
    states = {row["input"]: row["dp_states"] for row in table}

    assert states == {"fuel_whole": 6 * 101, "fuel_tenths": 6 * 1001}
