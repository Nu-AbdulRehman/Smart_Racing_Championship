"""Breadth-first and depth-first search over the road graph, plus the checks built on them.
Both searches are iterative, so large generated graphs never hit Python's recursion limit."""

from collections import deque
from dataclasses import dataclass, field

from srace.core.graph import Edge, Graph
from srace.core.instrumentation import Counters, Tracer, record


@dataclass(slots=True)
class BFSResult:
    """dist_edges is the fewest-edge distance from the source; parent rebuilds paths."""

    dist_edges: dict[int, int]
    parent: dict[int, int | None]
    order: list[int]
    parent_edge: dict[int, int | None] = field(default_factory=dict)

    def path_to(self, vertex: int) -> list[int] | None:
        """Vertices from the source to vertex, or None if vertex was not reached."""
        if vertex not in self.parent:
            return None

        path = []
        current: int | None = vertex
        while current is not None:
            path.append(current)
            current = self.parent[current]

        path.reverse()

        return path


@dataclass(slots=True)
class DFSResult:
    """back_edges holds (edge_id, from_vertex, to_vertex); each one closes a cycle."""

    order: list[int] = field(default_factory=list)
    parent: dict[int, int | None] = field(default_factory=dict)
    parent_edge: dict[int, int | None] = field(default_factory=dict)
    discovery: dict[int, int] = field(default_factory=dict)
    finish: dict[int, int] = field(default_factory=dict)
    back_edges: list[tuple[int, int, int]] = field(default_factory=list)
    clock: int = 0


@dataclass(slots=True)
class DFSFrame:
    """One explicit-stack entry: a vertex and how far through its exits we are."""

    vertex: int
    entering_edge: int | None
    exits: list[tuple[Edge, int]]
    next_index: int = 0


def count_edge(counters: Counters | None) -> None:
    if counters is not None:
        counters.add("edges_examined")


def bfs(
    g: Graph,
    src: int,
    dst: int | None = None,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> BFSResult:
    """Fewest-edge distances from src over open edges; stops once dst leaves the queue.
    Time O(V+E), space O(V)."""
    is_instrumented = counters is not None or tracer is not None
    result = BFSResult({src: 0}, {src: None}, [], {src: None})
    queue = deque([src])

    if is_instrumented:
        record("enqueue", {"vertex": src, "depth": 0}, counters, tracer)

    while queue:
        vertex = queue.popleft()
        result.order.append(vertex)

        if is_instrumented:
            payload = {"vertex": vertex, "depth": result.dist_edges[vertex]}
            record("visit", payload, counters, tracer)

        if vertex == dst:
            break

        expand_bfs_vertex(g, vertex, queue, result, counters, tracer)

    return result


def expand_bfs_vertex(
    g: Graph,
    vertex: int,
    queue: deque,
    result: BFSResult,
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    is_instrumented = counters is not None or tracer is not None

    for edge, other in g.neighbors(vertex):
        count_edge(counters)

        if other in result.dist_edges:
            continue

        result.dist_edges[other] = result.dist_edges[vertex] + 1
        result.parent[other] = vertex
        result.parent_edge[other] = edge.id
        queue.append(other)

        if is_instrumented:
            payload = {"vertex": other, "depth": result.dist_edges[other], "edge": edge.id}
            record("enqueue", payload, counters, tracer)


def dfs(
    g: Graph,
    src: int,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> DFSResult:
    """Depth-first search from src with discovery and finish times and back edges.
    Time O(V+E), space O(V)."""
    result = DFSResult()
    explore_tree(g, src, result, counters, tracer)

    return result


def discover(
    vertex: int,
    parent: int | None,
    edge_id: int | None,
    result: DFSResult,
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    result.discovery[vertex] = result.clock
    result.clock += 1

    result.parent[vertex] = parent
    result.parent_edge[vertex] = edge_id
    result.order.append(vertex)

    if counters is not None or tracer is not None:
        payload = {"vertex": vertex, "time": result.discovery[vertex], "phase": "discover"}
        record("visit", payload, counters, tracer)


def explore_tree(
    g: Graph,
    root: int,
    result: DFSResult,
    counters: Counters | None,
    tracer: Tracer | None,
) -> None:
    discover(root, None, None, result, counters, tracer)
    stack = [DFSFrame(root, None, list(g.neighbors(root)))]

    while stack:
        frame = stack[-1]

        if frame.next_index == len(frame.exits):
            stack.pop()
            result.finish[frame.vertex] = result.clock
            result.clock += 1
            continue

        edge, other = frame.exits[frame.next_index]
        frame.next_index += 1
        count_edge(counters)

        if other not in result.discovery:
            discover(other, frame.vertex, edge.id, result, counters, tracer)
            stack.append(DFSFrame(other, edge.id, list(g.neighbors(other))))

            if tracer is not None:
                record("enqueue", {"vertex": other, "structure": "stack"}, None, tracer)

        # Turning straight back along the road we came in on is not a cycle.
        elif other not in result.finish and edge.id != frame.entering_edge:
            result.back_edges.append((edge.id, frame.vertex, other))


def undirected_exits(g: Graph, vertex: int) -> list[tuple[Edge, int]]:
    """Open edges at vertex with direction ignored, each listed once."""
    exits = list(g.neighbors(vertex))

    for edge, other in g.predecessors(vertex):
        if edge.directed:
            exits.append((edge, other))

    return exits


def components(
    g: Graph,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> list[list[int]]:
    """Groups of vertices joined by open roads, ignoring one-way direction.
    Time O(V+E), space O(V)."""
    seen: set[int] = set()
    groups = []

    for root in g.vertices:
        if root in seen:
            continue

        groups.append(collect_component(g, root, seen, counters, tracer))

    return groups


def collect_component(
    g: Graph,
    root: int,
    seen: set[int],
    counters: Counters | None,
    tracer: Tracer | None,
) -> list[int]:
    seen.add(root)
    stack = [root]
    members = []

    while stack:
        vertex = stack.pop()
        members.append(vertex)

        if counters is not None or tracer is not None:
            record("visit", {"vertex": vertex}, counters, tracer)

        for _edge, other in undirected_exits(g, vertex):
            count_edge(counters)

            if other not in seen:
                seen.add(other)
                stack.append(other)

    return members


def find_cycle(
    g: Graph,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> list[int] | None:
    """Edge ids of one drivable cycle (no U-turn on the same road), or None if acyclic.
    Time O(V+E), space O(V)."""
    result = DFSResult()

    for root in g.vertices:
        if root not in result.discovery:
            explore_tree(g, root, result, counters, tracer)

        if result.back_edges:
            return cycle_from_back_edge(result, result.back_edges[0])

    return None


def cycle_from_back_edge(result: DFSResult, back_edge: tuple[int, int, int]) -> list[int]:
    edge_id, from_vertex, to_vertex = back_edge
    cycle_edges = []

    # to_vertex is an ancestor of from_vertex, so the tree path joins them.
    vertex = from_vertex
    while vertex != to_vertex:
        cycle_edges.append(result.parent_edge[vertex])
        vertex = result.parent[vertex]

    cycle_edges.reverse()
    cycle_edges.append(edge_id)

    return cycle_edges


MANDATORY_TYPES = ("start", "finish", "checkpoint")


def dead_ends(
    g: Graph,
    finish: int,
    start: int | None = None,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> list[int]:
    """Non-mandatory vertices a car can reach from start but cannot leave toward the
    finish without a U-turn. Time O(E * max degree), space O(E)."""
    if start is None:
        start = finish

    reachable = reachable_moves(g, start, counters)
    good = moves_reaching_finish(g, finish, counters, tracer)
    stuck = []

    for vertex in g.vertices.values():
        if vertex.type.value in MANDATORY_TYPES:
            continue

        if is_stuck_vertex(g, vertex.id, reachable, good):
            stuck.append(vertex.id)

    return stuck


def is_stuck_vertex(g: Graph, vertex_id: int, reachable: set, good: set) -> bool:
    has_arrival = False

    for edge, _tail in g.predecessors(vertex_id):
        move = (edge.id, vertex_id)
        if move not in reachable:
            continue

        has_arrival = True
        if move in good:
            return False

    return has_arrival


def reachable_moves(g: Graph, start: int, counters: Counters | None) -> set:
    """Moves (edge id, arrival vertex) a car can drive from start without a U-turn."""
    seen = set()
    stack = []

    for edge, other in g.neighbors(start):
        seen.add((edge.id, other))
        stack.append((edge.id, other))

    while stack:
        edge_id, vertex = stack.pop()

        for edge, other in g.neighbors(vertex):
            count_edge(counters)
            move = (edge.id, other)

            if edge.id != edge_id and move not in seen:
                seen.add(move)
                stack.append(move)

    return seen


def moves_reaching_finish(
    g: Graph,
    finish: int,
    counters: Counters | None,
    tracer: Tracer | None,
) -> set:
    """Iterative DFS on the reversed move graph, starting from every arrival at finish."""
    is_instrumented = counters is not None or tracer is not None
    good = set()
    stack = []

    for edge, _tail in g.predecessors(finish):
        good.add((edge.id, finish))
        stack.append((edge.id, finish))

    while stack:
        edge_id, vertex = stack.pop()
        tail = g.edges[edge_id].other(vertex)

        if is_instrumented:
            record("visit", {"vertex": tail, "edge": edge_id}, counters, tracer)

        # Any arrival at tail by a different road can continue along this good move.
        for edge, _before in g.predecessors(tail):
            count_edge(counters)
            move = (edge.id, tail)

            if edge.id != edge_id and move not in good:
                good.add(move)
                stack.append(move)

    return good


def bounded_simple_paths(
    g: Graph,
    s: int,
    t: int,
    max_paths: int = 20,
    max_len: int = 40,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
    max_steps: int | None = None,
) -> list[list[int]]:
    """Up to max_paths simple s-to-t paths (edge ids) of at most max_len edges, in DFS order.
    Exponential in the worst case; max_steps caps the edges examined, giving time O(max_steps)."""
    if s == t:
        return [[]]

    paths: list[list[int]] = []
    path_edges: list[int] = []
    on_path = {s}
    stack = [DFSFrame(s, None, list(g.neighbors(s)))]
    steps = 0

    while stack and len(paths) < max_paths:
        if max_steps is not None and steps == max_steps:
            break

        frame = stack[-1]

        if frame.next_index == len(frame.exits):
            stack.pop()
            on_path.discard(frame.vertex)
            if path_edges:
                path_edges.pop()
            continue

        edge, other = frame.exits[frame.next_index]
        frame.next_index += 1
        count_edge(counters)
        steps += 1

        if other in on_path or len(path_edges) + 1 > max_len:
            continue

        if other == t:
            paths.append(path_edges + [edge.id])
            if tracer is not None:
                record("visit", {"path": paths[-1]}, None, tracer)
            continue

        path_edges.append(edge.id)
        on_path.add(other)
        stack.append(DFSFrame(other, edge.id, list(g.neighbors(other))))

    return paths


def bridges(
    g: Graph,
    counters: Counters | None = None,
    tracer: Tracer | None = None,
) -> list[int]:
    """Edge ids whose removal disconnects the road network (direction ignored), by DFS
    low-link. Time O(V+E), space O(V)."""
    discovery: dict[int, int] = {}
    low: dict[int, int] = {}
    found: list[int] = []

    for root in g.vertices:
        if root not in discovery:
            low_link_tree(g, root, discovery, low, found, counters)

    if tracer is not None:
        record("visit", {"bridges": list(found)}, None, tracer)

    return found


def low_link_tree(
    g: Graph,
    root: int,
    discovery: dict[int, int],
    low: dict[int, int],
    found: list[int],
    counters: Counters | None,
) -> None:
    discovery[root] = len(discovery)
    low[root] = discovery[root]
    stack = [DFSFrame(root, None, undirected_exits(g, root))]

    while stack:
        frame = stack[-1]

        if frame.next_index == len(frame.exits):
            stack.pop()
            if stack:
                finish_child(stack[-1], frame, discovery, low, found)
            continue

        edge, other = frame.exits[frame.next_index]
        frame.next_index += 1
        count_edge(counters)

        # Skip only the exact road we arrived on, so parallel roads still count.
        if edge.id == frame.entering_edge:
            continue

        if other in discovery:
            low[frame.vertex] = min(low[frame.vertex], discovery[other])
            continue

        discovery[other] = len(discovery)
        low[other] = discovery[other]
        stack.append(DFSFrame(other, edge.id, undirected_exits(g, other)))


def finish_child(
    parent: DFSFrame,
    child: DFSFrame,
    discovery: dict[int, int],
    low: dict[int, int],
    found: list[int],
) -> None:
    low[parent.vertex] = min(low[parent.vertex], low[child.vertex])

    if low[child.vertex] > discovery[parent.vertex]:
        found.append(child.entering_edge)
