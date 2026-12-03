"""Refuelling DP: how much to buy at each station so the route needs the least stop time.
dp[j][f] is the least stop time to arrive at stop j holding f whole fuel units."""

import math
from dataclasses import dataclass, field

from srace.core.instrumentation import Counters, Tracer, record


@dataclass(slots=True, frozen=True)
class RouteStop:
    stop_id: int
    can_refuel: bool


@dataclass(slots=True)
class RefuelPlan:
    """purchases lists (stop_id, amount) for every stop where the racer buys fuel."""

    is_feasible: bool
    total_stop_time: float
    purchases: list[tuple[int, int]] = field(default_factory=list)
    arrival_fuel: list[int] = field(default_factory=list)
    table: list[list[float]] = field(default_factory=list)
    reason: str = ""


@dataclass(slots=True, frozen=True)
class Leg:
    index: int
    fuel_needed: int
    purchase_cap: int
    stop_time: float


def check_inputs(stops: list[RouteStop], d: list[int], C: int, start_fuel: int) -> None:
    if not stops:
        raise ValueError("a route needs at least one stop")

    if len(d) != len(stops) - 1:
        raise ValueError("d needs one fuel cost per leg between stops")

    if start_fuel < 0 or start_fuel > C:
        raise ValueError("start fuel must be between 0 and the tank capacity")


def plan_refuel(
    stops: list[RouteStop],
    d: list[int],
    C: int,
    start_fuel: int,
    stop_time: float,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
    max_purchase: int | None = None,
) -> RefuelPlan:
    """Least total stop time to reach the last stop; d[j] is the fuel from stop j to j+1.
    Time O(m * C * P) with P = min(C, max_purchase), space O(m * C)."""
    check_inputs(stops, d, C, start_fuel)
    purchase_cap = C if max_purchase is None else min(C, max_purchase)

    table = [[math.inf] * (C + 1) for _ in stops]
    choice = [[None] * (C + 1) for _ in stops]
    table[0][start_fuel] = 0.0

    for j in range(len(stops) - 1):
        leg = Leg(j, d[j], purchase_cap, stop_time)
        fill_next_row(stops[j], leg, table, choice, counters, tracer)

    return build_plan(stops, table, choice)


def fill_next_row(
    stop: RouteStop,
    leg: Leg,
    table: list[list[float]],
    choice: list[list],
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    """Try every reachable fuel level at this stop and every allowed purchase."""
    capacity = len(table[0]) - 1

    for fuel in range(capacity + 1):
        if table[leg.index][fuel] == math.inf:
            continue

        most_to_buy = 0
        if stop.can_refuel:
            most_to_buy = min(capacity - fuel, leg.purchase_cap)

        least_to_buy = max(0, leg.fuel_needed - fuel)
        for amount in range(least_to_buy, most_to_buy + 1):
            relax_cell(fuel, amount, leg, table, choice, counters, tracer)


def relax_cell(
    fuel: int,
    amount: int,
    leg: Leg,
    table: list[list[float]],
    choice: list[list],
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    arrival = fuel + amount - leg.fuel_needed
    time = table[leg.index][fuel]

    if amount > 0:
        time += leg.stop_time

    next_row = leg.index + 1
    if time >= table[next_row][arrival]:
        return

    table[next_row][arrival] = time
    choice[next_row][arrival] = (fuel, amount)

    if counters is not None or tracer is not None:
        payload = {"row": next_row, "col": arrival, "value": time}
        record("dp_cell", payload, counters, tracer)


def best_final_fuel(last_row: list[float]) -> int | None:
    # Least time wins; among equal times keep the most fuel left.
    best_fuel = None

    for fuel in range(len(last_row) - 1, -1, -1):
        if best_fuel is None or last_row[fuel] < last_row[best_fuel]:
            best_fuel = fuel

    if last_row[best_fuel] == math.inf:
        return None

    return best_fuel


def first_unreachable_stop(stops: list[RouteStop], table: list[list[float]]) -> int:
    for j in range(len(stops)):
        if min(table[j]) == math.inf:
            return stops[j].stop_id

    return stops[-1].stop_id


def build_plan(stops: list[RouteStop], table: list[list[float]], choice: list[list]) -> RefuelPlan:
    last = len(stops) - 1
    fuel = best_final_fuel(table[last])

    if fuel is None:
        stop_id = first_unreachable_stop(stops, table)
        reason = f"no fuel plan reaches stop {stop_id}"
        return RefuelPlan(False, math.inf, table=table, reason=reason)

    purchases = []
    arrival_fuel = [fuel]

    for j in range(last, 0, -1):
        previous_fuel, amount = choice[j][fuel]
        if amount > 0:
            purchases.append((stops[j - 1].stop_id, amount))

        fuel = previous_fuel
        arrival_fuel.append(fuel)

    purchases.reverse()
    arrival_fuel.reverse()

    return RefuelPlan(True, table[last][arrival_fuel[-1]], purchases, arrival_fuel, table)
