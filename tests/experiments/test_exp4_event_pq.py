from experiments.exp4_event_pq import order_rows, summary_table, timing_rows
from experiments.harness import TIMED_RUNS


def test_timing_rows_cover_heap_and_scheduler():
    rows = timing_rows((50, 80), (50,))

    # 50 runs every mix for both workloads; 80 is the largest size, so only its two mixes.
    assert len(rows) == (6 * 2 + 2) * TIMED_RUNS
    algorithms = {row["algorithm"] for row in summary_table(rows)}
    assert algorithms == {"min_heap", "event_scheduler"}


def test_scheduler_pushes_an_expiry_for_every_event():
    table = summary_table(timing_rows((40,), (40,)))

    for row in table:
        if row["algorithm"] == "event_scheduler" and row["input"] == "cancel0_spread":
            assert row["operations"] == 40 * 2 + 40 * 2


def test_popped_order_equals_sorted_live_events():
    for row in order_rows((200, 500)):
        assert row["order_matches_sort"]
        assert row["popped"] + row["cancelled"] == row["n"]
