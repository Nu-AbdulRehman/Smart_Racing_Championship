import pytest

from srace.core.graph import Edge, EffectiveEdge
from srace.core.models import Racer
from srace.engine.motion import advance_on_edge, leaves_from, racer_speed
from tests.engine.race_helpers import RULES

ROAD = Edge(1, 0, 1, 100.0, 10.0, 3)


def state(speed_cap: float | None = None, has_oil: bool = False) -> EffectiveEdge:
    return EffectiveEdge(False, 1.0, speed_cap, has_oil, 0.0)


def test_speed_is_capped_then_slowed_by_oil_then_boosted_by_nitro():
    assert racer_speed(ROAD, state(), RULES, False) == pytest.approx(10.0)
    assert racer_speed(ROAD, state(speed_cap=4.0), RULES, False) == pytest.approx(4.0)

    oil = RULES.race.oil_speed_factor
    assert racer_speed(ROAD, state(has_oil=True), RULES, False) == pytest.approx(10.0 * oil)

    boost = RULES.nitro.speed_multiplier
    assert racer_speed(ROAD, state(speed_cap=4.0), RULES, True) == pytest.approx(4.0 * boost)


def test_advance_returns_leftover_time_at_the_end_of_the_edge():
    racer = Racer(0, "Solo", edge_id=1)

    assert advance_on_edge(racer, ROAD, 10.0, 4.0) == 0.0
    assert racer.edge_progress == pytest.approx(0.4)

    assert advance_on_edge(racer, ROAD, 10.0, 10.0) == pytest.approx(4.0)
    assert racer.edge_progress == 1.0


def test_directed_edges_only_leave_from_their_start():
    one_way = Edge(2, 0, 1, 10.0, 1.0, 1, directed=True)

    assert leaves_from(one_way, 0) and not leaves_from(one_way, 1)
    assert leaves_from(ROAD, 0) and leaves_from(ROAD, 1)
