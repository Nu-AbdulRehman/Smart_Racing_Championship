"""Autopilot: follows the cheapest checkpoint-ordered route under one cost preset.
Used for the player's autopilot and as the base the opponents build on."""

from srace.algorithms.routing import RoutePlan, needs_replan, plan_route
from srace.core.cost import CostModel, CostWeights
from srace.core.graph import Graph
from srace.core.models import Racer
from srace.engine.driver import Driver, RaceView
from srace.engine.motion import leaves_from
from srace.engine.resources import (
    fill_amount,
    needs_fuel_for_route,
    purchase_here,
    recommend_refuel,
)
from srace.engine.scheduler import AppliedBatch

# Shortest distance: the route the track validator proves can be refuelled.
DISTANCE_ONLY = CostWeights(distance=1.0, time=0.0, fuel=0.0, risk=0.0, obstacle=0.0)


def route_time(graph: Graph, route_edges: list[int], model: CostModel) -> float:
    """Planned driving time at normal speed under the current effects."""
    total = 0.0

    for edge_id in route_edges:
        edge = graph.edges[edge_id]
        total += model.effective_time(edge, graph.effective(edge))

    return total


def can_refuel_along(race: RaceView, racer: Racer, route_edges: list[int]) -> bool:
    return recommend_refuel(race.graph, racer, route_edges, race.rules).is_feasible


class RouteFollower(Driver):
    """fallback is a shortest-distance model, used when the preset's route has a stretch
    longer than a full tank between open stations."""

    def __init__(
        self, model: CostModel, fallback: CostModel | None = None, use_astar: bool = True
    ) -> None:
        self.model = model
        self.fallback = fallback
        self.use_astar = use_astar
        self.route: list[int] = []
        self.last_plan: RoutePlan | None = None

    def prepare(self, race: RaceView, racer: Racer) -> None:
        self.replan(race, racer)

    def replan(self, race: RaceView, racer: Racer) -> RoutePlan:
        """Plan from where the car is next free to turn; a car mid-edge keeps that edge first."""
        plan = self.plan_with(self.model, race, racer)

        if self.fallback is not None and not can_refuel_along(race, racer, self.route):
            fuel_safe = self.plan_with(self.fallback, race, racer)
            if can_refuel_along(race, racer, self.route):
                return fuel_safe

            plan = self.plan_with(self.model, race, racer)

        return plan

    def plan_with(self, model: CostModel, race: RaceView, racer: Racer) -> RoutePlan:
        plan = plan_route(race.graph, race.route_request(racer), model, self.use_astar)
        self.last_plan = plan

        self.route = []
        if racer.edge_id is not None:
            self.route.append(racer.edge_id)

        if plan.is_feasible:
            self.route.extend(plan.route_edges())

        return plan

    def is_route_usable(self, race: RaceView, racer: Racer) -> bool:
        if not self.route:
            return False

        edge = race.graph.edges[self.route[0]]
        return leaves_from(edge, racer.current_vertex) and not race.graph.is_blocked(edge)

    def choose_next_edge(self, race: RaceView, racer: Racer) -> int | None:
        if not self.is_route_usable(race, racer):
            self.replan(race, racer)

        if not self.is_route_usable(race, racer):
            return None

        return self.route[0]

    def on_arrival(self, race: RaceView, racer: Racer, edge_id: int) -> None:
        if self.route and self.route[0] == edge_id:
            self.route.pop(0)
        else:
            self.route = []

    def on_changes(self, race: RaceView, racer: Racer, batch: AppliedBatch) -> float | None:
        if not needs_replan(self.route, batch.touched_edges):
            return None

        old_time = route_time(race.graph, self.route, self.model)
        self.replan(race, racer)

        return route_time(race.graph, self.route, self.model) - old_time

    def want_refuel(self, race: RaceView, racer: Racer) -> int:
        """Buy what the refuelling DP says to buy here, only if the rest of the route needs it."""
        if not needs_fuel_for_route(race.graph, racer, self.route, race.rules):
            return 0

        plan = recommend_refuel(race.graph, racer, self.route, race.rules)
        if plan.is_feasible:
            return purchase_here(plan)

        return fill_amount(racer, race.rules)
