"""Pickup planner: which optional pickups are worth a detour, by 0/1 knapsack DP and by greedy.
Each item is an out-and-back detour from the player's route this lap; cost and benefit are time."""

from collections.abc import Callable
from dataclasses import dataclass, field, replace

from srace.algorithms.knapsack import KnapsackItem, dp_knapsack, greedy_knapsack
from srace.algorithms.shortest_path import dijkstra
from srace.core.cost import CostModel
from srace.core.graph import Edge, Graph, VertexType
from srace.core.models import Racer
from srace.core.track_io import Track
from srace.engine.autopilot import route_time
from srace.engine.driver import RaceView
from srace.engine.progress import index_in_lap
from srace.engine.resources import fill_amount, is_open_station, recommend_refuel, route_fuel

RoutePoint = tuple[int, int]
Distances = dict[int, float]


@dataclass(slots=True, frozen=True)
class PickupOption:
    """attach_index is the route vertex the detour leaves from and returns to."""

    item_id: int
    vertex_id: int
    kind: str
    attach_index: int
    cost: int
    benefit: int


@dataclass(slots=True)
class PickupPlan:
    """Costs and benefits are in cost units (rules.pickups.cost_unit seconds each)."""

    options: list[PickupOption] = field(default_factory=list)
    budget: int = 0
    dp_value: int = 0
    dp_chosen: list[int] = field(default_factory=list)
    greedy_value: int = 0
    greedy_chosen: list[int] = field(default_factory=list)
    route_edges: list[int] = field(default_factory=list)
    stop_vertices: list[int] = field(default_factory=list)
    is_feasible: bool = True
    reason: str = ""


def time_cost(graph: Graph, model: CostModel) -> Callable[[Edge], float]:
    def edge_seconds(edge: Edge) -> float:
        return model.effective_time(edge, graph.effective(edge))

    return edge_seconds


def lap_points(track: Track, racer: Racer, route_edges: list[int]) -> list[RoutePoint]:
    """(route index, vertex) for the rest of this lap; index i is reached after i route edges.
    A car part-way along a road starts at index 1, the end of that road."""
    graph = track.graph
    sequence = track.checkpoint_sequence
    next_index = index_in_lap(racer, track)
    here = racer.current_vertex

    points = [] if racer.edge_id is not None else [(0, here)]
    for index, edge_id in enumerate(route_edges, start=1):
        here = graph.edges[edge_id].other(here)
        points.append((index, here))

        if next_index < len(sequence) and here == sequence[next_index]:
            next_index += 1
        elif next_index == len(sequence) and here == track.lap_boundary_vertex:
            break

    return points


def candidate_vertices(
    graph: Graph, racer: Racer, max_charges: int, needs_fuel: bool
) -> list[tuple[int, str]]:
    """Active nitro pickups while a charge slot is free, and open stations while fuel is short."""
    found = []

    for vertex_id in sorted(graph.vertices):
        vertex = graph.vertices[vertex_id]
        is_nitro = vertex.type == VertexType.NITRO_PICKUP and vertex.active
        if is_nitro and racer.nitro_charges < max_charges:
            found.append((vertex_id, "nitro"))

        if needs_fuel and is_open_station(graph, vertex_id):
            found.append((vertex_id, "fuel"))

    return found


def cheapest_attach(
    points: list[RoutePoint], from_route: dict[int, Distances], back: Distances, vertex_id: int
) -> tuple[int, float] | None:
    """The route point with the shortest round trip to vertex_id; ties go to the earlier point."""
    best = None

    for index, route_vertex in points:
        out = from_route[route_vertex].get(vertex_id)
        home = back.get(route_vertex)
        if out is None or home is None:
            continue

        if best is None or out + home < best[1]:
            best = (index, out + home)

    return best


class PickupPlanner:
    def __init__(
        self, race: RaceView, racer: Racer, route_edges: list[int], model: CostModel
    ) -> None:
        self.race = race
        self.graph = race.graph
        self.rules = race.rules
        self.racer = racer
        self.route = list(route_edges)
        self.cost_fn = time_cost(self.graph, model)
        self.model = model

    def units(self, seconds: float) -> int:
        return round(seconds / self.rules.pickups.cost_unit)

    def fuel_shortfall(self) -> int:
        return route_fuel(self.graph, self.route, self.rules) - self.racer.fuel

    def benefit_seconds(self, kind: str) -> float:
        """Nitro: time saved over one boost. Fuel: the shortfall it covers, in driving seconds."""
        if kind == "nitro":
            nitro = self.rules.nitro
            return nitro.duration * (1.0 - 1.0 / nitro.speed_multiplier)

        fuel = route_fuel(self.graph, self.route, self.rules)
        seconds_per_unit = route_time(self.graph, self.route, self.model) / max(1, fuel)
        covered = min(self.fuel_shortfall(), fill_amount(self.racer, self.rules))

        return covered * seconds_per_unit

    def options(self) -> list[PickupOption]:
        points = lap_points(self.race.track, self.racer, self.route)
        candidates = candidate_vertices(
            self.graph, self.racer, self.rules.nitro.max_charges, self.fuel_shortfall() > 0
        )

        from_route: dict[int, Distances] = {}
        for _index, route_vertex in points:
            from_route[route_vertex] = dijkstra(
                self.graph, route_vertex, None, self.cost_fn
            ).distances

        found = []
        for vertex_id, kind in candidates:
            option = self.option(vertex_id, kind, points, from_route)
            if option is not None:
                found.append(option)

        return self.independent(found)

    def independent(self, options: list[PickupOption]) -> list[PickupOption]:
        """Keeps items whose benefits add up: one station, since one stop covers the shortfall,
        and one nitro per free charge slot. Cheapest first; ids are then numbered in order."""
        free_slots = self.rules.nitro.max_charges - self.racer.nitro_charges
        kept = cheapest_of(options, "fuel", 1) + cheapest_of(options, "nitro", free_slots)

        numbered = []
        for item_id, option in enumerate(kept):
            numbered.append(replace(option, item_id=item_id))

        return numbered

    def option(
        self,
        vertex_id: int,
        kind: str,
        points: list[RoutePoint],
        from_route: dict[int, Distances],
    ) -> PickupOption | None:
        back = dijkstra(self.graph, vertex_id, None, self.cost_fn).distances
        attach = cheapest_attach(points, from_route, back, vertex_id)
        benefit = self.units(self.benefit_seconds(kind))

        if attach is None or benefit <= 0:
            return None

        seconds = attach[1] + (self.rules.fuel.stop_time if kind == "fuel" else 0.0)
        cost = self.units(seconds)

        # A detour that costs more time than it saves is never worth taking.
        if cost >= benefit:
            return None

        return PickupOption(0, vertex_id, kind, attach[0], cost, benefit)

    def plan(self) -> PickupPlan:
        """DP and greedy over the same items and budget; the route follows the DP's choice."""
        options = self.options()
        items = [KnapsackItem(option.item_id, option.cost, option.benefit) for option in options]
        budget = self.units(self.rules.pickups.detour_budget)

        dp_value, dp_chosen, _table = dp_knapsack(items, budget)
        greedy_value, greedy_chosen = greedy_knapsack(items, budget)

        plan = PickupPlan(
            options=options,
            budget=budget,
            dp_value=dp_value,
            dp_chosen=sorted(dp_chosen),
            greedy_value=greedy_value,
            greedy_chosen=sorted(greedy_chosen),
        )
        self.attach_route(plan)

        return plan

    def attach_route(self, plan: PickupPlan) -> None:
        """Splices the DP's detours into the route, latest first so earlier indexes stay valid,
        then checks the result still has a feasible refuel plan."""
        route = list(self.route)
        chosen = [option for option in plan.options if option.item_id in plan.dp_chosen]

        for option in sorted(chosen, key=attach_order, reverse=True):
            route_vertex = vertex_at(
                self.graph, self.racer.current_vertex, route, option.attach_index
            )
            out = dijkstra(self.graph, route_vertex, option.vertex_id, self.cost_fn).path_edges
            back = dijkstra(self.graph, option.vertex_id, route_vertex, self.cost_fn).path_edges
            route = route[: option.attach_index] + out + back + route[option.attach_index :]

            if option.kind == "fuel":
                plan.stop_vertices.append(option.vertex_id)

        plan.route_edges = route
        refuel = recommend_refuel(self.graph, self.racer, route, self.rules)
        if not refuel.is_feasible:
            plan.is_feasible = False
            plan.reason = refuel.reason


def cheapest_of(options: list[PickupOption], kind: str, count: int) -> list[PickupOption]:
    matching = []
    for option in options:
        if option.kind == kind:
            matching.append(option)

    matching.sort(key=cost_order)
    return matching[: max(0, count)]


def cost_order(option: PickupOption) -> tuple[int, int]:
    return option.cost, option.vertex_id


def attach_order(option: PickupOption) -> tuple[int, int]:
    return option.attach_index, option.item_id


def vertex_at(graph: Graph, start: int, route_edges: list[int], index: int) -> int:
    here = start

    for edge_id in route_edges[:index]:
        here = graph.edges[edge_id].other(here)

    return here
