from experiments.exp4_event_pq import order_rows, summary_table, timing_rows
from experiments.harness import TIMED_RUNS


def test_timing_rows_cover_heap_and_scheduler():
    rows = timing_rows((50, 80), (50,))

    # 50 runs every mix for push, pop and scheduler; 80 is the largest, so two mixes, no scheduler.
    assert len(rows) == (6 * 3 + 2 * 2) * TIMED_RUNS
    algorithms = {row["algorithm"] for row in summary_table(rows)}
    assert algorithms == {"heap_push", "heap_pop", "event_scheduler"}


def test_push_and_pop_phases_count_their_own_operations():
    table = summary_table(timing_rows((60,), ()))

    for row in table:
        if row["algorithm"] == "heap_push":
            assert row["operations"] == 60
        if row["algorithm"] == "heap_pop" and row["input"] == "cancel0_spread":
            assert row["operations"] == 60
        assert row["mean_ns"] > 0


def test_scheduler_pushes_an_expiry_for_every_event():
    table = summary_table(timing_rows((40,), (40,)))

    for row in table:
        if row["algorithm"] == "event_scheduler" and row["input"] == "cancel0_spread":
            assert row["operations"] == 40 * 2 + 40 * 2


def test_popped_order_equals_sorted_live_events():
    for row in order_rows((200, 500)):
        assert row["order_matches_sort"]
        assert row["popped"] + row["cancelled"] == row["n"]
