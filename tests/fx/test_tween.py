from types import SimpleNamespace

import pytest

from srace.fx.tween import Tween, TweenGroup, in_out_sine, linear, out_back, out_cubic


@pytest.mark.parametrize("ease", [linear, out_cubic, out_back, in_out_sine])
def test_easings_start_at_zero_and_end_at_one(ease):
    assert ease(0.0) == pytest.approx(0.0)
    assert ease(1.0) == pytest.approx(1.0)


def test_out_back_overshoots():
    assert max(out_back(t / 100) for t in range(101)) > 1.0


def test_tween_reaches_target_and_finishes():
    row = SimpleNamespace(y=0.0)
    tween = Tween(row, "y", 100.0, 0.4, out_cubic)

    tween.update(0.2)
    assert 50 < row.y < 100

    tween.update(1.0)
    assert row.y == 100.0
    assert tween.is_done


def test_group_drops_finished_and_replaces_same_attribute():
    row = SimpleNamespace(y=0.0, alpha=0.0)
    group = TweenGroup()
    group.add(Tween(row, "y", 10.0, 1.0))
    group.add(Tween(row, "alpha", 1.0, 0.1))

    group.add(Tween(row, "y", -10.0, 1.0))
    assert len(group) == 2

    group.update(0.5)
    assert len(group) == 1
    assert row.y == pytest.approx(-5.0)
