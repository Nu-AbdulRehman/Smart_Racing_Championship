"""Map overlays for the Track Explorer: the chosen route, the other preset routes, the cycle,
dead ends, reachability and the planned fuel stops. State is shown by shape, not hue alone."""

import pygame

from srace.ui.camera import Camera
from srace.ui.explorer.effects import ExplorerEffects, route_part
from srace.ui.explorer.state import ExplorerState
from srace.ui.lab.graph_view import draw_edges
from srace.ui.track_paint import edge_points
from srace.ui.track_renderer import TrackRenderer, midpoint

Point = tuple[float, float]


def vertex_point(state: ExplorerState, camera: Camera, vertex_id: int) -> Point:
    vertex = state.graph.vertices[vertex_id]
    return camera.world_to_screen(vertex.x, vertex.y)


def draw_cross(
    surface: pygame.Surface, color: pygame.Color, center: Point, size: int, width: int
) -> None:
    x, y = center
    pygame.draw.line(surface, color, (x - size, y - size), (x + size, y + size), width)
    pygame.draw.line(surface, color, (x - size, y + size), (x + size, y - size), width)


def draw_label(
    surface: pygame.Surface, renderer: TrackRenderer, text: str, at: Point, token: str, marks: dict
) -> None:
    """Labels sit up and to the right of their point, by the label_offset in config."""
    label = renderer.theme.text(text, "display_bold", renderer.config["label_size"], token)
    dx, dy = marks["label_offset"]
    surface.blit(label, (round(at[0]) + dx, round(at[1]) - label.get_height() - dy))


def draw_routes(
    surface: pygame.Surface,
    renderer: TrackRenderer,
    camera: Camera,
    state: ExplorerState,
    fraction: float,
) -> None:
    """Other preset routes as thin neutral lines, the active preset's route as accent dots.
    A fresh route is drawn only up to fraction of its length, so it grows from FROM."""
    selected = state.selected_option()
    theme = renderer.theme
    marks = state.config["marks"]

    for option in state.options:
        if option is not selected:
            width = marks["line_width"]
            draw_edges(surface, theme, renderer, camera, option.path_edges, "text.muted", width)

    if selected is not None:
        shown = route_part(selected.path_edges, fraction)
        width = marks["route_width"]
        draw_edges(surface, theme, renderer, camera, shown, "accent", width)
        renderer.draw_route(surface, camera, shown)


def draw_old_route(
    surface: pygame.Surface, renderer: TrackRenderer, camera: Camera, effects: ExplorerEffects
) -> None:
    """The route before a reroute, its dots fading out while the new one draws."""
    fade = 1.0 - effects.redraw_fraction()
    if fade <= 0.0 or not effects.old_route:
        return

    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    renderer.draw_route(overlay, camera, effects.old_route)
    overlay.set_alpha(round(255 * fade))
    surface.blit(overlay, (0, 0))


def draw_cycle(
    surface: pygame.Surface, renderer: TrackRenderer, camera: Camera, state: ExplorerState
) -> None:
    if not state.cycle_edges:
        return

    marks = state.config["marks"]
    draw_edges(
        surface, renderer.theme, renderer, camera, state.cycle_edges, "text", marks["cycle_width"]
    )

    # Label the middle road of the cycle, away from the start where FROM usually sits.
    middle = state.graph.edges[state.cycle_edges[len(state.cycle_edges) // 2]]
    at = camera.world_to_screen(*midpoint(edge_points(state.graph, middle)))
    draw_label(surface, renderer, "CYCLE", at, "text", marks)


def draw_vertices(
    surface: pygame.Surface, renderer: TrackRenderer, camera: Camera, state: ExplorerState
) -> None:
    """Reached vertices are dots, cut-off ones are crosses, dead ends get a hollow square."""
    theme = renderer.theme
    size = renderer.config["marker_radius"]
    marks = state.config["marks"]

    for vertex_id in state.graph.vertices:
        center = vertex_point(state, camera, vertex_id)

        if vertex_id not in state.reachable:
            draw_cross(surface, theme["text.muted"], center, size // 2, marks["line_width"])
        else:
            pygame.draw.circle(surface, theme["text.muted"], center, marks["dot_radius"])

        if vertex_id in state.dead_ends:
            square = pygame.Rect(0, 0, size * 2, size * 2)
            square.center = (round(center[0]), round(center[1]))
            pygame.draw.rect(surface, theme["text"], square, marks["line_width"])


def draw_endpoints(
    surface: pygame.Surface, renderer: TrackRenderer, camera: Camera, state: ExplorerState
) -> None:
    """FROM is a solid disc; TO is an accent ring, crossed out when it cannot be reached."""
    theme = renderer.theme
    marks = state.config["marks"]
    size = renderer.config["marker_radius"]
    ring = size + marks["ring_gap"]

    source = vertex_point(state, camera, state.source)
    pygame.draw.circle(surface, theme["text"], source, size)
    draw_label(surface, renderer, "FROM", source, "text", marks)

    target = vertex_point(state, camera, state.target)
    pygame.draw.circle(surface, theme["accent"], target, ring, marks["route_width"])
    draw_label(surface, renderer, "TO", target, "accent.text", marks)

    if not state.is_target_reachable():
        draw_cross(surface, theme["accent"], target, ring, marks["route_width"])


def fuel_labels(state: ExplorerState) -> dict[int, str]:
    """One label per station, listing every planned purchase there across the laps."""
    labels: dict[int, str] = {}
    if state.advice is None or not state.advice.refuel.is_feasible:
        return labels

    for vertex_id, amount in state.advice.refuel_stops:
        labels[vertex_id] = labels.get(vertex_id, "FUEL") + f" +{amount}"

    return labels


def draw_fuel_stops(
    surface: pygame.Surface, renderer: TrackRenderer, camera: Camera, state: ExplorerState
) -> None:
    """Planned purchases, painted just below each station so they clear the road label."""
    offset = state.config["fuel_label_offset"]

    for vertex_id, text in fuel_labels(state).items():
        at = vertex_point(state, camera, vertex_id)
        draw_label(surface, renderer, text, (at[0], at[1] + offset), "text", state.config["marks"])


def draw_map(
    surface: pygame.Surface,
    renderer: TrackRenderer,
    camera: Camera,
    state: ExplorerState,
    effects: ExplorerEffects,
) -> None:
    """Everything on the map, back to front. Reads the state and effects; never changes them."""
    renderer.draw(surface, camera, effects.vfx.hatch_fractions())

    draw_cycle(surface, renderer, camera, state)
    draw_old_route(surface, renderer, camera, effects)
    draw_routes(surface, renderer, camera, state, effects.redraw_fraction())
    draw_vertices(surface, renderer, camera, state)

    draw_fuel_stops(surface, renderer, camera, state)
    draw_endpoints(surface, renderer, camera, state)
