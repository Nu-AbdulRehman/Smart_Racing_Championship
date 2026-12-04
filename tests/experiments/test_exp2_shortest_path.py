from experiments.exp2_shortest_path import (
    QUERY_COUNT,
    classify,
    query_rows,
    summary_table,
    timing_rows,
    workloads,
)


def test_queries_give_equal_costs_and_astar_never_expands_more():
    rows = query_rows(workloads((5,), (40,)))

    assert len(rows) == 6 * QUERY_COUNT
    for row in rows:
        assert row["costs_equal"]
        assert row["astar_vs_dijkstra"] in ("fewer", "equal")


def test_summary_has_one_row_per_algorithm_and_input():
    table = summary_table(timing_rows(workloads((5,), (40,))))

    assert len(table) == 2 * 6
    for row in table:
        assert row["heap_ops"] > 0


def test_classify():
    assert classify(10, 4) == "fewer"
    assert classify(4, 4) == "equal"
    assert classify(4, 10) == "more"
