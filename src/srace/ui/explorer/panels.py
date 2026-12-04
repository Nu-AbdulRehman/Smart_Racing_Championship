"""Text for the Track Explorer side panel, built as (text, colour token) lines.
Building the lines is separate from drawing them, so tests can read the panel without a screen."""

from typing import Any

import pygame

from srace.core.graph import VertexType
from srace.engine.pickups import TENTHS_PER_SECOND
from srace.ui.explorer.state import ExplorerState
from srace.ui.theme import Theme

Line = tuple[str, str]
GAP: Line = ("", "text")


def vertex_name(vertex_id: int) -> str:
    return f"V{vertex_id}"


def names_of(vertex_ids: list[int]) -> str:
    names = []
    for vertex_id in vertex_ids:
        names.append(vertex_name(vertex_id))

    if not names:
        return "NONE"

    return " ".join(names)


def shorten(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text

    return text[: limit - 3] + "..."


def header_lines(state: ExplorerState, config: dict[str, Any]) -> list[Line]:
    if state.report.ok:
        title = f"{state.track.name.upper()}   {state.laps} LAPS"
        return [(title, "text"), ("VALIDATOR: TRACK ACCEPTED", "text.muted")]

    lines = [(f"REJECTED CANDIDATE   SEED {state.track.seed}", "text")]
    lines.append(("VALIDATOR: CANDIDATE REJECTED", "accent.text"))
    for reason in state.report.reasons[: config["max_reasons"]]:
        lines.append((reason.upper(), "accent.text"))

    return lines


def pair_lines(state: ExplorerState) -> list[Line]:
    source = vertex_name(state.source)
    target = vertex_name(state.target)
    total = state.graph.vertex_count()

    lines = [
        (f"FROM {source}   TO {target}", "text"),
        (f"BFS REACHES {len(state.reachable)} OF {total} VERTICES FROM {source}", "text.muted"),
    ]

    if not state.is_target_reachable():
        lines.append((f"WARNING: {target} CANNOT BE REACHED FROM {source}", "accent.text"))
        return lines

    counts = state.search_counts
    effort = f"A* EXPANDED {counts.astar_expanded}   DIJKSTRA {counts.dijkstra_expanded}"
    lines.append((effort, "text.muted"))

    return lines


def structure_lines(state: ExplorerState) -> list[Line]:
    cycle = "NO CYCLE"
    if state.cycle_edges:
        cycle = f"DFS CYCLE OF {len(state.cycle_edges)} ROADS"

    return [(f"DEAD ENDS {names_of(state.dead_ends)}", "text.muted"), (cycle, "text.muted")]


def band_title(state: ExplorerState) -> Line:
    source = vertex_name(state.source)
    target = vertex_name(state.target)

    if not state.is_target_reachable():
        return f"NO ROUTE: {target} CANNOT BE REACHED FROM {source}", "accent.text"

    return f"ROUTES TO {target}, COST TERMS UNDER {state.preset.upper()}", "text"


def path_length(state: ExplorerState, path_edges: list[int]) -> float:
    total = 0.0
    for edge_id in path_edges:
        total += state.graph.edges[edge_id].distance

    return total


def alternative_lines(state: ExplorerState) -> list[Line]:
    lines = [(f"ALTERNATIVE ROUTES (DFS, FIRST {state.config['max_alternatives']})", "text")]
    if not state.alternatives:
        lines.append(("NONE: NO OPEN ROUTE", "text.muted"))

    for index, path_edges in enumerate(state.alternatives, start=1):
        length = path_length(state, path_edges)
        lines.append((f"{index}   {len(path_edges)} ROADS   LENGTH {length:.0f}", "text.muted"))

    return lines


def stops_text(stops: list[tuple[int, int]], limit: int) -> str:
    parts = []
    for vertex_id, amount in stops[:limit]:
        parts.append(f"{vertex_name(vertex_id)} +{amount}")

    if len(stops) > limit:
        parts.append(f"AND {len(stops) - limit} MORE")

    return "   ".join(parts)


def pickup_names(state: ExplorerState, vertex_ids: list[int]) -> str:
    kinds = {}
    for pickup in state.advice.pickups:
        kinds[pickup.vertex_id] = "FUEL"
        if pickup.kind == VertexType.NITRO_PICKUP:
            kinds[pickup.vertex_id] = "NITRO"

    names = []
    for vertex_id in vertex_ids:
        names.append(f"{kinds[vertex_id]} {vertex_name(vertex_id)}")

    if not names:
        return "NOTHING"

    return "  ".join(names)


def refuel_lines(state: ExplorerState, config: dict[str, Any]) -> list[Line]:
    refuel = state.advice.refuel
    if not refuel.is_feasible:
        return [(f"REFUEL DP: NOT FEASIBLE, {refuel.reason}".upper(), "accent.text")]

    stops = state.advice.refuel_stops
    summary = f"REFUEL DP: {len(stops)} STOPS, {refuel.total_stop_time:.1f} S STANDING"
    if not stops:
        return [(summary, "text")]

    return [(summary, "text"), (stops_text(stops, config["max_listed_stops"]), "text.muted")]


def resource_lines(state: ExplorerState, config: dict[str, Any]) -> list[Line]:
    lines = [(f"FULL RACE ON {state.preset.upper()}  (P CHANGES)", "text")]
    if state.advice is None:
        lines.append((f"NO RACE ROUTE: {state.race_plan.reason}".upper(), "accent.text"))
        return lines

    advice = state.advice
    lines.extend(refuel_lines(state, config))
    detour = advice.budget / TENTHS_PER_SECOND
    lines.append((f"PICKUPS WITHIN {detour:.1f} S OF DETOUR", "text"))

    optimal = pickup_names(state, advice.optimal_ids)
    quick = pickup_names(state, advice.quick_ids)
    lines.append((f"OPTIMAL (DP) {advice.optimal_value:.1f} S: {optimal}", "text.muted"))
    lines.append((f"QUICK (GREEDY) {advice.quick_value:.1f} S: {quick}", "text.muted"))

    return lines


def panel_lines(state: ExplorerState, config: dict[str, Any]) -> list[Line]:
    lines = header_lines(state, config) + [GAP] + pair_lines(state) + structure_lines(state)
    lines += [GAP] + alternative_lines(state) + [GAP] + resource_lines(state, config)

    shortened = []
    for text, token in lines:
        shortened.append((shorten(text, config["max_line_chars"]), token))

    return shortened


def draw_lines(
    surface: pygame.Surface,
    theme: Theme,
    lines: list[Line],
    top_left: tuple[int, int],
    config: dict[str, Any],
) -> None:
    left, top = top_left

    for text, token in lines:
        if text:
            surface.blit(theme.text(text, "display", config["text_size"], token), (left, top))
            top += config["line_gap"]
        else:
            top += config["section_gap"]
