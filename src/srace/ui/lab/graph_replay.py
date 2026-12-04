"""Rebuilds what the graph view shows after the first `index` trace steps of a graph run.
Vertex states follow the plan: unvisited, frontier, current, visited, finalized."""

from dataclasses import dataclass, field

from srace.ui.lab.runs import LabRun

UNVISITED = "unvisited"
FRONTIER = "frontier"
CURRENT = "current"
VISITED = "visited"
FINALIZED = "finalized"


@dataclass(slots=True)
class GraphState:
    vertex_state: dict[int, str] = field(default_factory=dict)
    labels: dict[int, str] = field(default_factory=dict)
    flash_edges: list[int] = field(default_factory=list)
    tree_edges: list[int] = field(default_factory=list)
    rejected_edges: list[int] = field(default_factory=list)
    path_edges: list[int] = field(default_factory=list)
    alert_edges: list[int] = field(default_factory=list)
    log: list[str] = field(default_factory=list)
    current: int | None = None
    is_finished: bool = False
    is_compact: bool = False


def make_current(state: GraphState, vertex: int, settled_as: str) -> None:
    if state.current is not None:
        state.vertex_state[state.current] = settled_as

    state.current = vertex
    state.vertex_state[vertex] = CURRENT


def apply_traversal(state: GraphState, algorithm: str, kind: str, payload: dict) -> None:
    vertex = payload.get("vertex")
    if vertex is None:
        return

    if kind == "enqueue" and state.vertex_state.get(vertex, UNVISITED) == UNVISITED:
        state.vertex_state[vertex] = FRONTIER
        if "depth" in payload:
            state.labels[vertex] = str(payload["depth"])

    if kind == "visit":
        make_current(state, vertex, VISITED)
        label = payload.get("depth", payload.get("time"))
        state.labels[vertex] = str(label)


def apply_search(state: GraphState, algorithm: str, kind: str, payload: object) -> None:
    if not isinstance(payload, dict):
        return

    if kind == "relax":
        vertex = payload["vertex"]
        state.vertex_state[vertex] = FRONTIER
        state.flash_edges.append(payload["edge"])
        state.labels[vertex] = search_label(algorithm, payload, state.is_compact)

    if kind == "visit":
        make_current(state, payload["vertex"], FINALIZED)
        state.labels[payload["vertex"]] = search_label(algorithm, payload, state.is_compact)


def search_label(algorithm: str, payload: dict, is_compact: bool) -> str:
    g = payload["g"]
    if algorithm == "astar" and is_compact:
        return f"f{g + payload['h']:.2f}"

    if algorithm == "astar":
        h = payload["h"]
        return f"g{g:.2f} h{h:.2f} f{g + h:.2f}"

    return f"{g:.2f}"


def apply_prim(state: GraphState, algorithm: str, kind: str, payload: object) -> None:
    if not isinstance(payload, dict):
        return

    if kind == "enqueue":
        make_current(state, payload["vertex"], VISITED)

    if kind == "visit" and payload["action"] == "accept":
        state.tree_edges.append(payload["edge"])
        state.flash_edges.append(payload["edge"])

    if kind == "visit" and payload["action"] == "reject":
        state.rejected_edges.append(payload["edge"])


def apply_backtracking(state: GraphState, algorithm: str, kind: str, payload: object) -> None:
    if not isinstance(payload, dict):
        return

    line = f"{payload['action'].upper()} {payload['target']}"
    if payload["rule"]:
        line += f"  {payload['rule']}"

    state.log.append(line)


APPLIERS = {
    "bfs": apply_traversal,
    "dfs": apply_traversal,
    "dijkstra": apply_search,
    "astar": apply_search,
    "prim": apply_prim,
    "backtracking": apply_backtracking,
}


def finish(state: GraphState, run: LabRun) -> None:
    state.is_finished = True
    result = run.result

    if run.algorithm in ("dijkstra", "astar"):
        state.path_edges = list(result.path_edges)
    if run.algorithm == "dfs":
        for edge_id, _, _ in result.back_edges:
            state.alert_edges.append(edge_id)

    if run.algorithm == "backtracking" and result is not None:
        state.log.append(f"PLACED {len(result.checkpoints)} CHECKPOINTS")
    if run.algorithm == "backtracking" and result is None:
        state.log.append("NO PLACEMENT WITHIN THE STEP BUDGET")


def graph_state(run: LabRun, index: int, flash_steps: int, is_compact: bool = False) -> GraphState:
    """State after steps[0:index]; edge flashes only keep the last `flash_steps` steps.
    Compact labels (A* shows f only) are used when two runs share the screen."""
    state = GraphState(is_compact=is_compact)
    apply = APPLIERS[run.algorithm]
    flash_from = max(0, index - flash_steps)

    for position, step in enumerate(run.steps[:index]):
        flashes_before = len(state.flash_edges)
        apply(state, run.algorithm, step.kind, step.payload)

        if position < flash_from:
            del state.flash_edges[flashes_before:]

    if index >= len(run.steps):
        finish(state, run)

    return state
