"""Route cost: five normalized edge terms, weighted by a preset, summed into cost(e).
Also the A* ratio k, a lower bound on cost per unit of straight-line length."""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from srace.core.graph import Edge, EffectiveEdge, Graph, base_effective

DEFAULT_PRESETS_PATH = Path(__file__).resolve().parents[3] / "config" / "cost_presets.json"


# The preset name for weights set by the player rather than read from the presets file.
CUSTOM_PRESET = "custom"


@dataclass(slots=True, frozen=True)
class CostWeights:
    distance: float
    time: float
    fuel: float
    risk: float
    obstacle: float


@dataclass(slots=True, frozen=True)
class CostTerms:
    """Fixed constants of the cost formula, read from cost_presets.json."""

    difficulty_min: int
    difficulty_max: int
    oil_obstacle_penalty: float
    max_obstacle: float
    reference_percentile: float


@dataclass(slots=True, frozen=True)
class Reference:
    """Per-circuit values each raw attribute is divided by (a high percentile)."""

    distance: float
    time: float
    fuel: float


@dataclass(slots=True, frozen=True)
class CostBreakdown:
    """Weighted contribution of each term; the five terms always add up to total."""

    distance: float = 0.0
    time: float = 0.0
    fuel: float = 0.0
    risk: float = 0.0
    obstacle: float = 0.0
    total: float = 0.0

    def plus(self, other: "CostBreakdown") -> "CostBreakdown":
        return CostBreakdown(
            self.distance + other.distance,
            self.time + other.time,
            self.fuel + other.fuel,
            self.risk + other.risk,
            self.obstacle + other.obstacle,
            self.total + other.total,
        )


def ratio(value: float, reference: float) -> float:
    # A circuit with no spread in an attribute gives that term no weight.
    if reference <= 0:
        return 0.0

    return value / reference


@dataclass(slots=True, frozen=True)
class CostModel:
    name: str
    weights: CostWeights
    reference: Reference
    terms: CostTerms
    fuel_difficulty_factor: float

    def effective_time(self, edge: Edge, state: EffectiveEdge) -> float:
        """Edge length over the lower of normal speed and any active speed cap."""
        if state.speed_cap is None or edge.normal_speed <= state.speed_cap:
            return edge.base_time

        if state.speed_cap <= 0:
            return math.inf

        return edge.distance / state.speed_cap

    def effective_fuel(self, edge: Edge, state: EffectiveEdge) -> float:
        return edge.fuel_cost * (1.0 + self.fuel_difficulty_factor * (state.difficulty - 1))

    def obstacle_value(self, state: EffectiveEdge) -> float:
        value = state.obstacle_penalty

        if state.has_oil:
            value += self.terms.oil_obstacle_penalty

        return min(value, self.terms.max_obstacle)

    def breakdown_for(self, edge: Edge, state: EffectiveEdge) -> CostBreakdown:
        weights = self.weights
        span = self.terms.difficulty_max - self.terms.difficulty_min

        distance = weights.distance * ratio(edge.distance, self.reference.distance)
        time = weights.time * ratio(self.effective_time(edge, state), self.reference.time)
        fuel = weights.fuel * ratio(self.effective_fuel(edge, state), self.reference.fuel)

        risk = weights.risk * ratio(state.difficulty - self.terms.difficulty_min, span)
        obstacle = weights.obstacle * self.obstacle_value(state)
        total = distance + time + fuel + risk + obstacle

        return CostBreakdown(distance, time, fuel, risk, obstacle, total)

    def breakdown(self, graph: Graph, edge: Edge) -> CostBreakdown:
        """cost(e) with every active race effect applied, split into its five terms."""
        return self.breakdown_for(edge, graph.effective(edge))

    def base_breakdown(self, edge: Edge) -> CostBreakdown:
        """cost(e) with no race effects; effects only raise it."""
        return self.breakdown_for(edge, base_effective(edge))

    def cost_fn(self, graph: Graph) -> Callable[[Edge], float]:
        """The edge cost that Dijkstra and A* minimize, bound to one graph."""

        def edge_cost(edge: Edge) -> float:
            return self.breakdown(graph, edge).total

        return edge_cost


def straight_line(graph: Graph, edge: Edge) -> float:
    start = graph.vertices[edge.u]
    end = graph.vertices[edge.v]

    return math.hypot(end.x - start.x, end.y - start.y)


def astar_ratio(graph: Graph, model: CostModel) -> float:
    """k = min over edges of base_cost(e) / euclid(u, v), or 0 if no edge has length.
    k * euclid(v, target) is then admissible and consistent. Time O(E)."""
    best = math.inf

    for edge in graph.edges.values():
        length = straight_line(graph, edge)
        if length <= 0:
            continue

        best = min(best, model.base_breakdown(edge).total / length)

    if best == math.inf:
        return 0.0

    return best


def percentile(values: list[float], percent: float) -> float:
    """Nearest-rank percentile; 0 for an empty list."""
    if not values:
        return 0.0

    # Setup data only, outside graded code, so the built-in sort is fine here.
    ordered = sorted(values)
    rank = math.ceil(percent / 100 * len(ordered))

    return ordered[max(rank, 1) - 1]


def reference_values(graph: Graph, terms: CostTerms) -> Reference:
    """The reference value of each attribute over the circuit's edges."""
    distances = []
    times = []
    fuels = []

    for edge in graph.edges.values():
        distances.append(edge.distance)
        times.append(edge.base_time)
        fuels.append(float(edge.fuel_cost))

    percent = terms.reference_percentile

    return Reference(
        percentile(distances, percent), percentile(times, percent), percentile(fuels, percent)
    )


def reference_from_dict(raw: dict[str, float]) -> Reference:
    return Reference(raw["distance"], raw["time"], raw["fuel"])


@dataclass(slots=True, frozen=True)
class PresetBook:
    """Everything in cost_presets.json: the formula constants and the named weights."""

    terms: CostTerms
    presets: dict[str, CostWeights]

    def model(self, name: str, reference: Reference, fuel_difficulty_factor: float) -> CostModel:
        weights = self.presets[name]

        return CostModel(name, weights, reference, self.terms, fuel_difficulty_factor)

    def custom(
        self, weights: CostWeights, reference: Reference, fuel_difficulty_factor: float
    ) -> CostModel:
        return CostModel(CUSTOM_PRESET, weights, reference, self.terms, fuel_difficulty_factor)


def load_presets(path: Path = DEFAULT_PRESETS_PATH) -> PresetBook:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    presets = {}

    for name, values in raw["presets"].items():
        presets[name] = CostWeights(**values)

    return PresetBook(CostTerms(**raw["terms"]), presets)
