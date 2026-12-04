"""Checkpoint-aware route planning: one search per leg, in checkpoint order, for every lap left.
Also the Track Explorer route comparison: one optimum per preset plus a DFS alternative."""

from dataclasses import dataclass, field

from srace.algorithms.shortest_path import CostFn, PathResult, astar, dijkstra, make_heuristic
from srace.algorithms.traversal import bounded_simple_paths
from srace.core.cost import CostBreakdown, CostModel, astar_ratio
from srace.core.graph import Graph
from srace.core.instrumentation import Counters, Tracer


@dataclass(slots=True)
class RouteRequest:
    """Where a racer is and what is left: next_checkpoint_index counts within the current lap,
    and laps_remaining includes the current lap."""

    current_vertex: int
    checkpoint_sequence: list[int]
    lap_boundary_vertex: int
    next_checkpoint_index: int = 0
    laps_remaining: int = 1


@dataclass(slots=True)
class RoutePlan:
    legs: list[PathResult] = field(default_factory=list)
    total_cost: float = 0.0
    breakdown: CostBreakdown = field(default_factory=CostBreakdown)
    is_feasible: bool = True
    reason: str = ""

    def route_edges(self) -> list[int]:
        edges = []

        for leg in self.legs:
            edges.extend(leg.path_edges)

        return edges


@dataclass(slots=True)
class RouteOption:
    """One candidate route with its raw totals and its cost breakdown under each preset."""

    labels: list[str]
    path_edges: list[int]
    distance: float
    time: float
    fuel: float
    max_difficulty: float
    breakdowns: dict[str, CostBreakdown] = field(default_factory=dict)


def leg_targets(request: RouteRequest) -> list[int]:
    """Every vertex the racer must reach next, in order, up to the end of the last lap."""
    targets = []
    if request.laps_remaining <= 0:
        return targets

    sequence = request.checkpoint_sequence
    targets.extend(sequence[request.next_checkpoint_index :])
    targets.append(request.lap_boundary_vertex)

    for _lap in range(request.laps_remaining - 1):
        targets.extend(sequence)
        targets.append(request.lap_boundary_vertex)

    return targets


def plan_route(
    g: Graph,
    racer_state: RouteRequest,
    preset: CostModel,
    use_astar: bool = True,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> RoutePlan:
    """Cheapest route through every remaining checkpoint in order, leg by leg.
    Time O(L * (V+E) log V) for L distinct legs; repeated laps reuse their legs."""
    cost_fn = preset.cost_fn(g)
    k = astar_ratio(g, preset)
    plan = RoutePlan()
    leg_cache: dict[tuple[int, int], PathResult] = {}
    here = racer_state.current_vertex

    for target in leg_targets(racer_state):
        if (here, target) not in leg_cache:
            hooks = (counters, tracer)
            leg_cache[(here, target)] = search_leg(g, here, target, cost_fn, k, use_astar, hooks)

        leg = leg_cache[(here, target)]
        if not leg.is_found:
            plan.is_feasible = False
            plan.reason = f"no open route from vertex {here} to vertex {target}"
            return plan

        plan.legs.append(leg)
        plan.total_cost += leg.cost
        here = target

    plan.breakdown = route_breakdown(g, plan.route_edges(), preset)

    return plan


def search_leg(
    g: Graph,
    here: int,
    target: int,
    cost_fn: CostFn,
    k: float,
    use_astar: bool,
    hooks: tuple[Counters | None, Tracer | None],
) -> PathResult:
    counters, tracer = hooks

    if use_astar:
        heuristic = make_heuristic(g, target, k)
        return astar(g, here, target, cost_fn, heuristic, counters, tracer)

    return dijkstra(g, here, target, cost_fn, counters, tracer)


def route_breakdown(g: Graph, path_edges: list[int], model: CostModel) -> CostBreakdown:
    total = CostBreakdown()

    for edge_id in path_edges:
        total = total.plus(model.breakdown(g, g.edges[edge_id]))

    return total


def needs_replan(route_edges: list[int], changed_edges: list[int]) -> bool:
    """True when a blocked or re-costed edge lies on the racer's remaining route."""
    for edge_id in changed_edges:
        if edge_id in route_edges:
            return True

    return False


def compare_routes(
    g: Graph,
    src: int,
    dst: int,
    presets: dict[str, CostModel],
    counters: Counters | None = None,
    tracer: Tracer | None = None,
    max_steps: int | None = None,
) -> list[RouteOption]:
    """The Dijkstra optimum under each preset (merged when equal), then one DFS alternative.
    Time O(P * (V+E) log V) plus the DFS enumeration, capped at max_steps edge checks."""
    options: list[RouteOption] = []

    for name, model in presets.items():
        found = dijkstra(g, src, dst, model.cost_fn(g), counters, tracer)
        if found.is_found:
            add_option(g, options, name, found.path_edges, presets)

    paths = bounded_simple_paths(g, src, dst, counters=counters, tracer=tracer, max_steps=max_steps)
    for path in paths:
        if find_option(options, path) is None:
            add_option(g, options, "alternative", path, presets)
            break

    return options


def find_option(options: list[RouteOption], path_edges: list[int]) -> RouteOption | None:
    for option in options:
        if option.path_edges == path_edges:
            return option

    return None


def add_option(
    g: Graph,
    options: list[RouteOption],
    label: str,
    path_edges: list[int],
    presets: dict[str, CostModel],
) -> None:
    existing = find_option(options, path_edges)
    if existing is not None:
        existing.labels.append(label)
        return

    option = route_totals(g, path_edges, next(iter(presets.values())))
    option.labels.append(label)

    for name, model in presets.items():
        option.breakdowns[name] = route_breakdown(g, path_edges, model)

    options.append(option)


def route_totals(g: Graph, path_edges: list[int], model: CostModel) -> RouteOption:
    """Raw distance, effective time and fuel, and the hardest edge along a route."""
    option = RouteOption([], list(path_edges), 0.0, 0.0, 0.0, 0.0)

    for edge_id in path_edges:
        edge = g.edges[edge_id]
        state = g.effective(edge)

        option.distance += edge.distance
        option.time += model.effective_time(edge, state)
        option.fuel += model.effective_fuel(edge, state)
        option.max_difficulty = max(option.max_difficulty, state.difficulty)

    return option
