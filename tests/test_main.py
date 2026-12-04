from main import finish_label
from srace.core.models import RaceResult


def make_result(finish_time: float | None, is_dnf: bool = False) -> RaceResult:
    return RaceResult(0, "Test", 1, finish_time, 2, 10, 100.0, is_dnf)


def test_finish_label_shows_the_time_a_dnf_or_the_time_limit():
    assert finish_label(make_result(512.345)) == "512.35 s"
    assert finish_label(make_result(None, is_dnf=True)) == "DNF"
    assert finish_label(make_result(None)) == "time limit"
