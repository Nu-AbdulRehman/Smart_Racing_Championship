"""The player's driver: preset autopilot plus the choices the Racing screen passes in.
Exit picks, preset changes and refuel amounts are queued here and used at the next vertex."""

from srace.core.cost import CUSTOM_PRESET, CostModel, CostWeights, PresetBook, Reference
from srace.core.graph import Graph
from srace.core.models import Racer
from srace.engine.autopilot import DISTANCE_ONLY, RouteFollower
from srace.engine.driver import RaceView
from srace.engine.motion import leaves_from
from srace.engine.resources import (
    fill_amount,
    is_open_station,
    recommend_refuel,
    route_stops,
)

# Exits are picked with keys 1 to 4.
MAX_EXITS = 4


def exits_from(graph: Graph, vertex_id: int) -> list[int]:
    """Open roads a car at vertex_id may take, by edge id, at most MAX_EXITS."""
    exits = []

    for edge_id in graph.adj[vertex_id] + graph.radj[vertex_id]:
        edge = graph.edges[edge_id]
        is_usable = leaves_from(edge, vertex_id) and not graph.is_blocked(edge)

        if is_usable and edge_id not in exits:
            exits.append(edge_id)

    exits.sort()
    return exits[:MAX_EXITS]


def decision_vertex(graph: Graph, racer: Racer) -> int:
    """Where the next choice happens: the end of the current road, or here if stopped."""
    if racer.edge_id is None:
        return racer.current_vertex

    return graph.edges[racer.edge_id].other(racer.current_vertex)


class PlayerDriver(RouteFollower):
    def __init__(
        self,
        book: PresetBook,
        reference: Reference,
        fuel_factor: float,
        preset: str,
        custom: CostWeights | None = None,
    ):
        self.book = book
        self.reference = reference
        self.fuel_factor = fuel_factor
        self.custom = custom

        fallback = book.custom(DISTANCE_ONLY, reference, fuel_factor)
        super().__init__(self.model_for(preset), fallback)
        self.preset = preset

        self.chosen_exit: int | None = None
        self.refuel_request: int | None = None
        self.planned_stops: list[int] = []
        self.has_new_order = False

    def preset_names(self) -> list[str]:
        """The named presets, plus Custom when the race was started with custom weights."""
        names = list(self.book.presets)
        if self.custom is not None:
            names.append(CUSTOM_PRESET)

        return names

    def model_for(self, preset: str) -> CostModel:
        if preset == CUSTOM_PRESET and self.custom is not None:
            return self.book.custom(self.custom, self.reference, self.fuel_factor)

        return self.book.model(preset, self.reference, self.fuel_factor)

    def set_preset(self, race: RaceView, racer: Racer, preset: str) -> None:
        self.preset = preset
        self.model = self.model_for(preset)

        self.replan(race, racer)
        self.has_new_order = True

    def choose_exit(self, edge_id: int) -> None:
        self.chosen_exit = edge_id
        self.has_new_order = True

    def follow(self, route_edges: list[int], stop_vertices: list[int]) -> None:
        """Drive a given route, such as a pickup plan, and fill up at its planned stations."""
        self.route = list(route_edges)
        self.planned_stops = list(stop_vertices)
        self.has_new_order = True

    def request_refuel(self, amount: int) -> None:
        """Amount to buy at the next open station; 0 declines the stop."""
        self.refuel_request = max(0, amount)

    def wants_retry(self) -> bool:
        is_new = self.has_new_order
        self.has_new_order = False

        return is_new

    def choose_next_edge(self, race: RaceView, racer: Racer) -> int | None:
        choice = self.chosen_exit
        self.chosen_exit = None

        if choice is not None and choice in exits_from(race.graph, racer.current_vertex):
            if not self.route or self.route[0] != choice:
                self.route = [choice]
            return choice

        return super().choose_next_edge(race, racer)

    def want_refuel(self, race: RaceView, racer: Racer) -> int:
        if self.refuel_request is None and racer.current_vertex in self.planned_stops:
            self.planned_stops.remove(racer.current_vertex)
            return fill_amount(racer, race.rules)

        if self.refuel_request is None:
            return super().want_refuel(race, racer)

        amount = self.refuel_request
        self.refuel_request = None

        return amount

    def recommended_refuel(self, race: RaceView, racer: Racer) -> int:
        """What the refuelling DP buys at the open station this car is driving to, or 0."""
        graph = race.graph
        if racer.edge_id is None or not is_open_station(graph, decision_vertex(graph, racer)):
            return 0

        stops, legs = route_stops(graph, racer.current_vertex, self.route, race.rules)
        if len(stops) < 2 or not stops[1].can_refuel:
            return 0

        plan = recommend_refuel(graph, racer, self.route, race.rules)
        if not plan.is_feasible:
            return fill_amount(racer, race.rules)

        return purchase_at(plan.purchases, 1)


def purchase_at(purchases: list[tuple[int, int]], stop_id: int) -> int:
    for purchase_stop, amount in purchases:
        if purchase_stop == stop_id:
            return amount

    return 0
