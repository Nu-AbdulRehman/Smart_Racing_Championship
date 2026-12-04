import math
from itertools import product

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from srace.algorithms.refuel import RouteStop, plan_refuel
from srace.core.instrumentation import Counters, Tracer

STOP_TIME = 3.0


def make_stops(refuel_flags: list[bool]) -> list[RouteStop]:
    stops = []

    for stop_id, can_refuel in enumerate(refuel_flags):
        stops.append(RouteStop(stop_id, can_refuel))

    return stops


def simulate(stops: list, d: list, capacity: int, start_fuel: int, purchases: list) -> bool:
    bought = dict(purchases)
    fuel = start_fuel

    for j in range(len(d)):
        fuel += bought.get(stops[j].stop_id, 0)
        if fuel > capacity or fuel < d[j]:
            return False

        fuel -= d[j]

    return True


def brute_force_stop_time(stops, d, capacity, start_fuel, cap) -> float:
    choices = []
    for stop in stops[:-1]:
        choices.append(range(cap + 1) if stop.can_refuel else range(1))

    best = math.inf
    for amounts in product(*choices):
        purchases = [(stops[j].stop_id, amounts[j]) for j in range(len(amounts))]

        if simulate(stops, d, capacity, start_fuel, purchases):
            stop_count = len([amount for amount in amounts if amount > 0])
            best = min(best, stop_count * STOP_TIME)

    return best


def test_single_stop_route_needs_nothing():
    plan = plan_refuel(make_stops([False]), [], 100, 50, STOP_TIME)

    assert plan.is_feasible
    assert plan.total_stop_time == 0
    assert plan.arrival_fuel == [50]


def test_full_tank_needs_no_stop():
    stops = make_stops([False, True, False])

    plan = plan_refuel(stops, [30, 30], 100, 100, STOP_TIME, max_purchase=40)

    assert plan.is_feasible
    assert plan.purchases == []
    assert plan.arrival_fuel == [100, 70, 40]


def test_one_stop_when_fuel_runs_short():
    stops = make_stops([False, True, False])

    plan = plan_refuel(stops, [30, 50], 100, 40, STOP_TIME, max_purchase=40)

    assert plan.is_feasible
    assert plan.total_stop_time == STOP_TIME
    assert len(plan.purchases) == 1
    assert plan.purchases[0][0] == 1
    assert simulate(stops, [30, 50], 100, 40, plan.purchases)


def test_insufficient_fuel_without_station_is_infeasible():
    stops = make_stops([False, False])

    plan = plan_refuel(stops, [20], 100, 10, STOP_TIME)

    assert not plan.is_feasible
    assert plan.total_stop_time == math.inf
    assert "stop 1" in plan.reason


def test_unavailable_station_cannot_be_used():
    stops = make_stops([False, False, False])

    plan = plan_refuel(stops, [10, 30], 100, 35, STOP_TIME, max_purchase=40)

    assert not plan.is_feasible
    assert "stop 2" in plan.reason


def test_purchase_cap_limits_each_stop():
    stops = make_stops([True, False])

    capped = plan_refuel(stops, [60], 100, 10, STOP_TIME, max_purchase=40)
    uncapped = plan_refuel(stops, [60], 100, 10, STOP_TIME)

    assert not capped.is_feasible
    assert uncapped.is_feasible


def test_tank_capacity_limits_purchase():
    stops = make_stops([True, False])

    plan = plan_refuel(stops, [60], 50, 10, STOP_TIME)

    assert not plan.is_feasible


def test_no_purchase_at_destination():
    stops = make_stops([False, True])

    plan = plan_refuel(stops, [10], 100, 20, STOP_TIME)

    assert plan.purchases == []
    assert plan.arrival_fuel == [20, 10]


def test_bad_inputs_are_rejected():
    with pytest.raises(ValueError):
        plan_refuel([], [], 100, 50, STOP_TIME)

    with pytest.raises(ValueError):
        plan_refuel(make_stops([False, False]), [], 100, 50, STOP_TIME)

    with pytest.raises(ValueError):
        plan_refuel(make_stops([False]), [], 100, 101, STOP_TIME)


def test_table_and_trace_cover_reachable_cells():
    stops = make_stops([True, True, False])
    counters = Counters()
    tracer = Tracer()

    plan = plan_refuel(stops, [5, 5], 10, 3, STOP_TIME, counters=counters, tracer=tracer)

    assert len(plan.table) == 3
    assert len(plan.table[0]) == 11
    assert counters.get("dp_cell") == len(tracer)
    assert tracer.steps[0].kind == "dp_cell"


route_cases = st.integers(1, 4).flatmap(
    lambda legs: st.tuples(
        st.lists(st.booleans(), min_size=legs + 1, max_size=legs + 1),
        st.lists(st.integers(0, 8), min_size=legs, max_size=legs),
        st.integers(0, 10),
        st.integers(1, 5),
    )
)


@settings(max_examples=150)
@given(route_cases)
def test_matches_brute_force_on_small_routes(case: tuple):
    flags, d, start_fuel, cap = case
    stops = make_stops(flags)
    capacity = 10

    plan = plan_refuel(stops, d, capacity, start_fuel, STOP_TIME, max_purchase=cap)
    expected = brute_force_stop_time(stops, d, capacity, start_fuel, cap)

    assert plan.total_stop_time == expected
    assert plan.is_feasible == (expected != math.inf)

    if plan.is_feasible:
        assert simulate(stops, d, capacity, start_fuel, plan.purchases)
        assert len(plan.purchases) * STOP_TIME == plan.total_stop_time
