"""Road network as adjacency lists: vertices, edges and their dynamic open/blocked state.
Built once per circuit; races only flip flags, the structure is never rebuilt."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from enum import Enum

from srace.core.rules import load_rules

# A road loaded as restricted keeps the speed restriction event's default cap for good.
RESTRICTED_SPEED_CAP = load_rules().event("speed_restriction").default_value


class VertexType(Enum):
    START = "start"
    FINISH = "finish"
    CHECKPOINT = "checkpoint"
    INTERSECTION = "intersection"
    FUEL_STATION = "fuel_station"
    NITRO_PICKUP = "nitro_pickup"
    DEAD_END = "dead_end"


class EdgeStatus(Enum):
    OPEN = "open"
    RESTRICTED = "restricted"
    BLOCKED = "blocked"


@dataclass(slots=True)
class Vertex:
    id: int
    x: float
    y: float
    type: VertexType = VertexType.INTERSECTION
    checkpoint_order: int | None = None
    active: bool = True


@dataclass(slots=True)
class Edge:
    """A road between u and v. An undirected edge can be driven both ways.
    obstacle_penalty (0 to 1) is a permanent obstacle that never expires."""

    id: int
    u: int
    v: int
    distance: float
    base_time: float
    fuel_cost: int
    difficulty: int = 1
    status: EdgeStatus = EdgeStatus.OPEN
    is_shortcut: bool = False
    directed: bool = False
    polyline: list[tuple[float, float]] = field(default_factory=list)
    obstacle_penalty: float = 0.0

    def other(self, vertex_id: int) -> int:
        if vertex_id == self.u:
            return self.v

        return self.u

    @property
    def normal_speed(self) -> float:
        if self.base_time <= 0:
            return 0.0

        return self.distance / self.base_time


@dataclass(slots=True, frozen=True)
class EffectiveEdge:
    """Edge state after active race effects; speed_cap None means no cap."""

    is_blocked: bool
    difficulty: float
    speed_cap: float | None
    has_oil: bool
    obstacle_penalty: float


EffectResolver = Callable[[Edge], EffectiveEdge]


def base_effective(edge: Edge) -> EffectiveEdge:
    is_blocked = edge.status == EdgeStatus.BLOCKED

    speed_cap = None
    if edge.status == EdgeStatus.RESTRICTED:
        speed_cap = RESTRICTED_SPEED_CAP

    return EffectiveEdge(
        is_blocked, float(edge.difficulty), speed_cap, False, edge.obstacle_penalty
    )


class Graph:
    """vertices and edges by id; adj maps a vertex to the ids of edges that leave it.
    radj maps a vertex to the ids of edges that arrive at it."""

    def __init__(self) -> None:
        self.vertices: dict[int, Vertex] = {}
        self.edges: dict[int, Edge] = {}
        self.adj: dict[int, list[int]] = {}
        self.radj: dict[int, list[int]] = {}
        self.resolver: EffectResolver = base_effective

    def add_vertex(self, vertex: Vertex) -> None:
        if vertex.id in self.vertices:
            raise ValueError(f"duplicate vertex id {vertex.id}")

        self.vertices[vertex.id] = vertex
        self.adj[vertex.id] = []
        self.radj[vertex.id] = []

    def add_edge(self, edge: Edge) -> None:
        if edge.id in self.edges:
            raise ValueError(f"duplicate edge id {edge.id}")

        if edge.u not in self.vertices or edge.v not in self.vertices:
            raise ValueError(f"edge {edge.id} joins an unknown vertex")

        self.edges[edge.id] = edge
        self.adj[edge.u].append(edge.id)
        self.radj[edge.v].append(edge.id)

        # A self-loop is listed once; an undirected road is listed at both ends.
        if not edge.directed and edge.u != edge.v:
            self.adj[edge.v].append(edge.id)
            self.radj[edge.u].append(edge.id)

    def neighbors(
        self, vertex_id: int, include_blocked: bool = False
    ) -> Iterator[tuple[Edge, int]]:
        """Yields (edge, other vertex) for every edge leaving vertex_id, in insertion order."""
        for edge_id in self.adj[vertex_id]:
            edge = self.edges[edge_id]

            if include_blocked or not self.is_blocked(edge):
                yield edge, edge.other(vertex_id)

    def predecessors(
        self, vertex_id: int, include_blocked: bool = False
    ) -> Iterator[tuple[Edge, int]]:
        """Yields (edge, other vertex) for every edge arriving at vertex_id."""
        for edge_id in self.radj[vertex_id]:
            edge = self.edges[edge_id]

            if include_blocked or not self.is_blocked(edge):
                yield edge, edge.other(vertex_id)

    def is_blocked(self, edge: Edge) -> bool:
        return edge.status == EdgeStatus.BLOCKED

    def set_edge_status(self, edge_id: int, status: EdgeStatus) -> None:
        self.edges[edge_id].status = status

    def set_vertex_active(self, vertex_id: int, active: bool) -> None:
        self.vertices[vertex_id].active = active

    def effective(self, edge: Edge) -> EffectiveEdge:
        """Edge state with active effects; the engine installs its resolver in `resolver`."""
        return self.resolver(edge)

    def vertex_count(self) -> int:
        return len(self.vertices)

    def edge_count(self) -> int:
        return len(self.edges)
