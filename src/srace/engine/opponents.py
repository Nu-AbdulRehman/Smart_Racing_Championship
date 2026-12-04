"""The three opponent strategies: stored route, shortcut taker and shortest distance.
All refuel below the fuel threshold, and also when the refuelling DP says the route needs it."""

from srace.algorithms.shortest_path import dijkstra
from srace.core.cost import CostModel
from srace.core.graph import Edge, Graph
from srace.core.models import Racer
from srace.core.track_io import Track
from srace.engine.autopilot import RouteFollower, route_time
from srace.engine.driver import Driver, RaceView
from srace.engine.motion import leaves_from
from srace.engine.resources import (
    edge_fuel,
    fill_amount,
    is_fuel_low,
    is_open_station,
    needs_fuel_for_route,
    purchase_here,
    recommend_refuel,
    route_fuel,
)
from srace.engine.scheduler import AppliedBatch


def distance_cost(edge: Edge) -> float:
    return edge.distance


def threshold_refuel(race: RaceView, racer: Racer, route_edges: list[int]) -> int:
    """Fill up below the threshold; above it, buy only what the DP says the route needs here."""
    if is_fuel_low(racer, race.rules):
        return fill_amount(racer, race.rules)

    if not needs_fuel_for_route(race.graph, racer, route_edges, race.rules):
        return 0

    plan = recommend_refuel(race.graph, racer, route_edges, race.rules)

    return purchase_here(plan) if plan.is_feasible else fill_amount(racer, race.rules)


def stored_routes(track: Track) -> tuple[list[int], dict[int, list[int]]]:
    """The track's main lap and its detours, with detour keys as edge ids."""
    routes = track.opponent_routes
    detours = {}

    for blocked_id, detour in routes.get("detours", {}).items():
        detours[int(blocked_id)] = list(detour)

    return list(routes.get("main", [])), detours


def is_drivable_from(graph: Graph, edge_ids: list[int], here: int) -> bool:
    for edge_id in edge_ids:
        edge = graph.edges[edge_id]
        if not leaves_from(edge, here):
            return False

        here = edge.other(here)

    return True


def detour_from(graph: Graph, detour: list[int], here: int) -> list[int] | None:
    """The stored detour, driven backwards when the route crosses its road the other way."""
    if is_drivable_from(graph, detour, here):
        return detour

    backwards = list(reversed(detour))
    if is_drivable_from(graph, backwards, here):
        return backwards

    return None


class FixedRouteAI(Driver):
    """Opponent 1: the stored main route every lap; the stored detour round a blocked road,
    otherwise it waits for the road to clear."""

    def __init__(self, main_route: list[int], detours: dict[int, list[int]]) -> None:
        self.main_route = main_route
        self.detours = detours
        self.route: list[int] = []

    def prepare(self, race: RaceView, racer: Racer) -> None:
        self.route = []

        for _lap in range(race.track.laps):
            self.route.extend(self.main_route)

    def choose_next_edge(self, race: RaceView, racer: Racer) -> int | None:
        if not self.route:
            return None

        is_blocked = race.graph.is_blocked(race.graph.edges[self.route[0]])
        if is_blocked and not self.take_detour(race.graph, racer.current_vertex):
            return None

        return self.route[0]

    def take_detour(self, graph: Graph, here: int) -> bool:
        detour = self.detours.get(self.route[0])
        if detour is None:
            return False

        detour = detour_from(graph, detour, here)
        if detour is None:
            return False

        for edge_id in detour:
            if graph.is_blocked(graph.edges[edge_id]):
                return False

        self.route = detour + self.route[1:]

        return True

    def on_arrival(self, race: RaceView, racer: Racer, edge_id: int) -> None:
        if self.route and self.route[0] == edge_id:
            self.route.pop(0)

    def want_refuel(self, race: RaceView, racer: Racer) -> int:
        return threshold_refuel(race, racer, self.route)


def open_shortcuts_from(graph: Graph, vertex_id: int) -> list[Edge]:
    """Open shortcuts a car at vertex_id may take, by edge id."""
    found = []

    for edge_id in range(max(graph.edges, default=-1) + 1):
        edge = graph.edges.get(edge_id)
        if edge is None or not edge.is_shortcut:
            continue

        if leaves_from(edge, vertex_id) and not graph.is_blocked(edge):
            found.append(edge)

    return found


def rejoin_index(
    graph: Graph, start: int, route: list[int], target: int, must_visit: set[int]
) -> int | None:
    """Index of the route edge that ends at target, if no must-visit vertex comes before it."""
    here = start

    for index, edge_id in enumerate(route):
        here = graph.edges[edge_id].other(here)
        if here == target:
            return index

        if here in must_visit:
            return None

    return None


class ShortcutAI(FixedRouteAI):
    """Opponent 2: the main route, but it takes any open shortcut that rejoins the route
    without skipping a checkpoint or the lap line. A closed shortcut is simply not taken."""

    def __init__(self, main_route: list[int], detours: dict[int, list[int]]) -> None:
        super().__init__(main_route, detours)
        self.skipped: list[int] = []

    def choose_next_edge(self, race: RaceView, racer: Racer) -> int | None:
        self.restore_if_closed(race.graph)
        self.take_shortcut(race, racer.current_vertex)

        return super().choose_next_edge(race, racer)

    def on_arrival(self, race: RaceView, racer: Racer, edge_id: int) -> None:
        super().on_arrival(race, racer, edge_id)
        self.skipped = []

    def restore_if_closed(self, graph: Graph) -> None:
        """Back onto the main route when the planned shortcut closes before the car is on it."""
        if not self.skipped or not graph.is_blocked(graph.edges[self.route[0]]):
            return

        self.route = self.skipped + self.route[1:]
        self.skipped = []

    def must_visit(self, track: Track) -> set[int]:
        return set(track.checkpoint_sequence) | {track.lap_boundary_vertex}

    def take_shortcut(self, race: RaceView, here: int) -> None:
        """Splices in the shortcut that jumps furthest ahead; ties go to the lower edge id."""
        graph = race.graph
        best_index = None
        best_edge = None

        for shortcut in open_shortcuts_from(graph, here):
            target = shortcut.other(here)
            index = rejoin_index(graph, here, self.route, target, self.must_visit(race.track))

            if index is None or self.route[index] == shortcut.id:
                continue

            if best_index is None or index > best_index:
                best_index, best_edge = index, shortcut.id

        if best_edge is not None:
            self.skipped = self.route[: best_index + 1]
            self.route = [best_edge] + self.route[best_index + 1 :]


class ShortestDistanceAI(RouteFollower):
    """Opponent 3: Dijkstra with a distance-only cost on every leg, re-planned after any event.
    When low on fuel with no open station in reach on its route, it heads to the nearest one."""

    def __init__(self, distance_model: CostModel) -> None:
        super().__init__(distance_model, fallback=None, use_astar=False)

    def on_changes(self, race: RaceView, racer: Racer, batch: AppliedBatch) -> float | None:
        if not batch.has_changes():
            return None

        old_time = route_time(race.graph, self.route, self.model)
        self.replan(race, racer)

        return route_time(race.graph, self.route, self.model) - old_time

    def choose_next_edge(self, race: RaceView, racer: Racer) -> int | None:
        is_low = is_fuel_low(racer, race.rules)
        is_short = needs_fuel_for_route(race.graph, racer, self.route, race.rules)

        if is_low and is_short and not self.has_station_in_reach(race, racer):
            self.head_for_station(race, racer)

        return super().choose_next_edge(race, racer)

    def has_station_in_reach(self, race: RaceView, racer: Racer) -> bool:
        here = racer.current_vertex
        used = 0

        for edge_id in self.route:
            edge = race.graph.edges[edge_id]
            used += edge_fuel(edge, race.graph.effective(edge), race.rules, False)
            here = edge.other(here)

            if used > racer.fuel:
                return False
            if is_open_station(race.graph, here):
                return True

        return False

    def head_for_station(self, race: RaceView, racer: Racer) -> None:
        """Nearest open station by distance that the tank can reach; ties go to the lower id."""
        best_cost = None
        best_path = None

        for vertex_id in range(max(race.graph.vertices, default=-1) + 1):
            if vertex_id == racer.current_vertex or vertex_id not in race.graph.vertices:
                continue
            if not is_open_station(race.graph, vertex_id):
                continue

            path = dijkstra(race.graph, racer.current_vertex, vertex_id, distance_cost)
            fuel = route_fuel(race.graph, path.path_edges, race.rules)

            if (
                path.is_found
                and fuel <= racer.fuel
                and (best_cost is None or path.cost < best_cost)
            ):
                best_cost, best_path = path.cost, path.path_edges

        if best_path is not None:
            self.route = list(best_path)

    def want_refuel(self, race: RaceView, racer: Racer) -> int:
        return threshold_refuel(race, racer, self.route)
