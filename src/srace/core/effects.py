"""Active effects on edges and vertices, and the resolver that turns them into road state.
Removing one effect recomputes from the rest, so overlapping effects never erase each other."""

from dataclasses import dataclass
from enum import Enum

from srace.core.graph import Edge, EdgeStatus, EffectiveEdge, Graph, base_effective

Target = tuple[str, int]


class EffectKind(Enum):
    BLOCK = "block"
    OIL = "oil"
    SPEED_CAP = "speed_cap"
    STATION = "station"
    NITRO = "nitro"


@dataclass(slots=True, frozen=True)
class ActiveEffect:
    """value is the oil penalty, the speed cap, or 1.0 / 0.0 for on / off effects.
    source is the rules.json event name that created it; expires_at is None if permanent."""

    effect_id: int
    kind: EffectKind
    value: float
    expires_at: float | None
    source: str


class EffectStore:
    """Effects per target, kept in the order they were added."""

    def __init__(self) -> None:
        self.effects_by_target: dict[Target, list[ActiveEffect]] = {}

    def add(self, target: Target, effect: ActiveEffect) -> None:
        self.effects_by_target.setdefault(target, []).append(effect)

    def active(self, target: Target) -> list[ActiveEffect]:
        return list(self.effects_by_target.get(target, []))

    def targets(self) -> list[Target]:
        return list(self.effects_by_target.keys())

    def remove(self, target: Target, effect_id: int) -> bool:
        effects = self.effects_by_target.get(target, [])

        for index, effect in enumerate(effects):
            if effect.effect_id == effect_id:
                del effects[index]
                self.forget_if_empty(target)
                return True

        return False

    def remove_by_source(self, target: Target, kind: EffectKind, source: str) -> list[ActiveEffect]:
        kept = []
        removed = []

        for effect in self.effects_by_target.get(target, []):
            if effect.kind == kind and effect.source == source:
                removed.append(effect)
            else:
                kept.append(effect)

        self.effects_by_target[target] = kept
        self.forget_if_empty(target)

        return removed

    def forget_if_empty(self, target: Target) -> None:
        if not self.effects_by_target.get(target):
            self.effects_by_target.pop(target, None)


def values_of(effects: list[ActiveEffect], kind: EffectKind) -> list[float]:
    values = []

    for effect in effects:
        if effect.kind == kind:
            values.append(effect.value)

    return values


def resolve_edge(
    edge: Edge,
    is_base_blocked: bool,
    effects: list[ActiveEffect],
    base_speed_cap: float | None = None,
) -> EffectiveEdge:
    """Fixed order: any block wins, then the largest oil penalty, then the smallest speed cap.
    base_speed_cap is the cap of a road loaded as restricted."""
    is_blocked = is_base_blocked or len(values_of(effects, EffectKind.BLOCK)) > 0
    oil_penalties = values_of(effects, EffectKind.OIL)

    speed_caps = values_of(effects, EffectKind.SPEED_CAP)
    if base_speed_cap is not None:
        speed_caps.append(base_speed_cap)

    difficulty = float(edge.difficulty)
    if oil_penalties:
        difficulty += max(oil_penalties)

    speed_cap = min(speed_caps) if speed_caps else None
    has_oil = len(oil_penalties) > 0

    return EffectiveEdge(is_blocked, difficulty, speed_cap, has_oil, edge.obstacle_penalty)


def status_of(state: EffectiveEdge) -> EdgeStatus:
    if state.is_blocked:
        return EdgeStatus.BLOCKED

    if state.has_oil or state.speed_cap is not None:
        return EdgeStatus.RESTRICTED

    return EdgeStatus.OPEN


def resolve_vertex(base_active: bool, effects: list[ActiveEffect]) -> bool:
    """The newest station or nitro effect decides; with none left the vertex is back to base."""
    is_active = base_active

    for effect in effects:
        if effect.kind in (EffectKind.STATION, EffectKind.NITRO):
            is_active = effect.value > 0

    return is_active


class EffectResolver:
    """Installs itself as graph.resolver and keeps edge status and vertex activity in step,
    so routing sees every active effect. Base state is the track as loaded."""

    def __init__(self, graph: Graph) -> None:
        self.graph = graph
        self.store = EffectStore()

        self.base_blocked: dict[int, bool] = {}
        self.base_speed_cap: dict[int, float | None] = {}
        for edge_id, edge in graph.edges.items():
            self.base_blocked[edge_id] = edge.status == EdgeStatus.BLOCKED
            self.base_speed_cap[edge_id] = base_effective(edge).speed_cap

        self.base_active: dict[int, bool] = {}
        for vertex_id, vertex in graph.vertices.items():
            self.base_active[vertex_id] = vertex.active

        graph.resolver = self.effective

    def effective(self, edge: Edge) -> EffectiveEdge:
        effects = self.store.active(("edge", edge.id))
        base_speed_cap = self.base_speed_cap[edge.id]

        return resolve_edge(edge, self.base_blocked[edge.id], effects, base_speed_cap)

    def is_vertex_active(self, vertex_id: int) -> bool:
        effects = self.store.active(("vertex", vertex_id))
        return resolve_vertex(self.base_active[vertex_id], effects)

    def set_base_open(self, edge_id: int, is_open: bool) -> None:
        """Opens or closes a road for good, as a shortcut toggle does."""
        self.base_blocked[edge_id] = not is_open
        self.refresh(("edge", edge_id))

    def set_base_active(self, vertex_id: int, is_active: bool) -> None:
        """Switches a vertex for good, as collecting a nitro pickup does."""
        self.base_active[vertex_id] = is_active
        self.refresh(("vertex", vertex_id))

    def add(self, target: Target, effect: ActiveEffect) -> None:
        self.store.add(target, effect)
        self.refresh(target)

    def remove(self, target: Target, effect_id: int) -> bool:
        was_removed = self.store.remove(target, effect_id)
        self.refresh(target)

        return was_removed

    def remove_by_source(self, target: Target, kind: EffectKind, source: str) -> list[ActiveEffect]:
        removed = self.store.remove_by_source(target, kind, source)
        self.refresh(target)

        return removed

    def refresh(self, target: Target) -> None:
        kind, target_id = target

        if kind == "edge":
            state = self.effective(self.graph.edges[target_id])
            self.graph.set_edge_status(target_id, status_of(state))
        else:
            self.graph.set_vertex_active(target_id, self.is_vertex_active(target_id))
