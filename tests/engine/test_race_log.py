from srace.engine.race_log import RaceLog


def test_line_format_sorts_details_and_fixes_float_precision():
    log = RaceLog()

    log.add(1.5, "LAP_COMPLETE", 2, lap=1, laps=3, time_cost=0.123456)

    assert log.lines == ["1.5000|LAP_COMPLETE|2|lap=1|laps=3|time_cost=0.1235"]


def test_equal_logs_hash_equal_and_different_logs_do_not():
    first = RaceLog()
    second = RaceLog()

    for log in (first, second):
        log.add(0.0, "RACE_START", None, laps=3)
    assert first.digest() == second.digest()

    second.add(1.0, "TICK")
    assert first.digest() != second.digest()
