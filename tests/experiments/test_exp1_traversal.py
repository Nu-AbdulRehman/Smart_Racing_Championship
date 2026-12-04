from experiments.exp1_traversal import check_rows, summary_table, timing_rows
from experiments.harness import TIMED_RUNS


def test_timing_rows_cover_both_searches_and_degrees():
    rows = timing_rows((50,), (2, 4))

    assert len(rows) == 2 * 2 * TIMED_RUNS
    table = summary_table(rows)
    assert len(table) == 4
    for row in table:
        assert row["visited"] == 50
        assert row["edges_examined"] == 2 * row["E"]


def test_correctness_checks_pass_on_small_inputs():
    for row in check_rows((60,), (2, 8)):
        assert row["bfs_matches_oracle"]
        assert row["dfs_reaches_all"]
        assert row["cycle_found_matches"]
        assert row["components"] == 1
