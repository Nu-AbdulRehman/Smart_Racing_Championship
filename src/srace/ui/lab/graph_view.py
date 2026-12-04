"""Draws a graph run on the circuit: vertex state by shape and tone, never by hue alone.
The final path is drawn in the accent colour; back edges and rejections get accent marks."""

import pygame

from srace.ui.camera import Camera
from srace.ui.lab import graph_replay
from srace.ui.lab.graph_replay import GraphState
from srace.ui.theme import Theme
from srace.ui.track_paint import edge_points
from srace.ui.track_renderer import TrackRenderer, dots_along, midpoint


def draw_vertex(surface, theme: Theme, center, vertex_state: str) -> None:
    if vertex_state == graph_replay.FRONTIER:
        pygame.draw.circle(surface, theme["text"], center, 7, 2)
    elif vertex_state == graph_replay.CURRENT:
        pygame.draw.circle(surface, theme["text"], center, 10)
    elif vertex_state == graph_replay.VISITED:
        pygame.draw.circle(surface, theme["text.muted"], center, 6)
    elif vertex_state == graph_replay.FINALIZED:
        pygame.draw.circle(surface, theme["text"], center, 6)
        tick = [
            (center[0] + 7, center[1] - 2),
            (center[0] + 10, center[1] + 2),
            (center[0] + 16, center[1] - 7),
        ]
        pygame.draw.lines(surface, theme["text"], False, tick, 2)
    else:
        pygame.draw.circle(surface, theme["road.asphalt"], center, 3)


def draw_edges(
    surface, theme: Theme, renderer: TrackRenderer, camera: Camera, edge_ids, token: str, width: int
) -> None:
    graph = renderer.graph

    for edge_id in edge_ids:
        points = []
        for x, y in edge_points(graph, graph.edges[edge_id]):
            points.append(camera.world_to_screen(x, y))

        pygame.draw.lines(surface, theme[token], False, points, width)


def draw_rejections(
    surface, theme: Theme, renderer: TrackRenderer, camera: Camera, edge_ids
) -> None:
    graph = renderer.graph

    for edge_id in edge_ids:
        x, y = camera.world_to_screen(*midpoint(edge_points(graph, graph.edges[edge_id])))
        pygame.draw.line(surface, theme["accent"], (x - 5, y - 5), (x + 5, y + 5), 2)
        pygame.draw.line(surface, theme["accent"], (x - 5, y + 5), (x + 5, y - 5), 2)


def draw_travelling_dots(
    surface: pygame.Surface, renderer: TrackRenderer, camera: Camera, edge_ids, offset: float
) -> None:
    """Dots that move along the final path; offset grows over time unless motion is reduced."""
    graph = renderer.graph
    spacing = renderer.config["route_dot_spacing"] * 3

    for edge_id in edge_ids:
        for x, y in dots_along(edge_points(graph, graph.edges[edge_id]), spacing, offset):
            pygame.draw.circle(surface, renderer.theme["text"], camera.world_to_screen(x, y), 3)


def draw_graph_state(
    surface: pygame.Surface,
    renderer: TrackRenderer,
    camera: Camera,
    state: GraphState,
    path_offset: float = 0.0,
) -> None:
    theme = renderer.theme
    renderer.draw(surface, camera)

    draw_edges(surface, theme, renderer, camera, state.tree_edges, "text.muted", 4)
    draw_edges(surface, theme, renderer, camera, state.flash_edges, "text", 3)
    draw_edges(surface, theme, renderer, camera, state.alert_edges, "accent", 3)
    draw_rejections(surface, theme, renderer, camera, state.rejected_edges)

    if state.path_edges:
        draw_edges(surface, theme, renderer, camera, state.path_edges, "accent", 4)
        draw_travelling_dots(surface, renderer, camera, state.path_edges, path_offset)

    for vertex in renderer.graph.vertices.values():
        center = camera.world_to_screen(vertex.x, vertex.y)
        draw_vertex(
            surface, theme, center, state.vertex_state.get(vertex.id, graph_replay.UNVISITED)
        )

        if vertex.id in state.labels:
            label = theme.text(state.labels[vertex.id], "display", 14, "text")
            surface.blit(label, (center[0] + 9, center[1] + 6))

    draw_log(surface, theme, state.log)


def draw_log(surface: pygame.Surface, theme: Theme, log: list[str]) -> None:
    """Last few backtracking decisions, newest at the bottom."""
    top = surface.get_height() - 24 * min(len(log), 8) - 16

    for line in log[-8:]:
        token = "accent.text" if line.startswith("REJECT") else "text"
        surface.blit(theme.text(line, "display", 16, token), (16, top))
        top += 24
