"""Painted ground signage: start grid, checkpoint gates, FUEL bays, nitro diamonds, DEAD END,
SHORTCUT text and one-way chevrons. Signage carries meaning so colour is never the only cue."""

import math

import pygame

from srace.core.graph import Graph, Vertex, VertexType
from srace.ui.track_paint import Painter, Point, edge_points, unit_normal


def road_direction_at(graph: Graph, vertex: Vertex) -> Point:
    """Unit direction of the first road touching the vertex, used to lay gates across it."""
    edge_ids = graph.adj[vertex.id] + graph.radj[vertex.id]
    if not edge_ids:
        return 1.0, 0.0

    edge = graph.edges[edge_ids[0]]
    points = edge_points(graph, edge)
    start, end = points[0], points[-1]

    length = math.dist(start, end) or 1.0
    return (end[0] - start[0]) / length, (end[1] - start[1]) / length


def paint_gate(painter: Painter, graph: Graph, vertex: Vertex, token: str, width: int) -> None:
    direction = road_direction_at(graph, vertex)
    half = painter.config["gate_length"] / 2

    start = painter.point(vertex.x - direction[1] * half, vertex.y + direction[0] * half)
    end = painter.point(vertex.x + direction[1] * half, vertex.y - direction[0] * half)

    pygame.draw.line(painter.surface, painter.theme[token], start, end, width)


def paint_label(painter: Painter, text: str, x: float, y: float, token: str = "road.paint") -> None:
    size = max(painter.config["min_paint_size"], painter.size(painter.config["paint_size"]))
    label = painter.theme.text(text, "display_bold", size, token)

    center = painter.point(x, y)
    painter.surface.blit(label, label.get_rect(center=center))


def paint_start_grid(painter: Painter, graph: Graph, vertex: Vertex) -> None:
    paint_gate(painter, graph, vertex, "road.paint", painter.size(3))
    direction = road_direction_at(graph, vertex)

    # Two staggered grid boxes behind the start line.
    box = painter.size(7)
    for slot in range(1, 3):
        side = 5 if slot % 2 else -5
        x = vertex.x - direction[0] * 12 * slot - direction[1] * side
        y = vertex.y - direction[1] * 12 * slot + direction[0] * side

        rect = pygame.Rect(0, 0, box, box)
        rect.center = painter.point(x, y)
        pygame.draw.rect(painter.surface, painter.theme["road.paint"], rect, 1)


def paint_diamond(painter: Painter, vertex: Vertex) -> None:
    radius = painter.config["marker_radius"]
    center_x, center_y = vertex.x, vertex.y

    corners = [
        painter.point(center_x, center_y - radius),
        painter.point(center_x + radius, center_y),
        painter.point(center_x, center_y + radius),
        painter.point(center_x - radius, center_y),
    ]
    pygame.draw.polygon(painter.surface, painter.theme["accent"], corners, painter.size(2))


def paint_vertex_marking(painter: Painter, graph: Graph, vertex: Vertex) -> None:
    offset = painter.config["gate_length"]

    if vertex.type == VertexType.START or vertex.type == VertexType.FINISH:
        paint_start_grid(painter, graph, vertex)

    elif vertex.type == VertexType.CHECKPOINT:
        paint_gate(painter, graph, vertex, "road.paint", painter.size(2))
        label_x = vertex.x + offset
        paint_label(painter, str(vertex.checkpoint_order), label_x, vertex.y - offset, "text")

    elif vertex.type == VertexType.FUEL_STATION:
        paint_label(painter, "FUEL", vertex.x, vertex.y)

    elif vertex.type == VertexType.NITRO_PICKUP:
        paint_diamond(painter, vertex)

    elif vertex.type == VertexType.DEAD_END:
        paint_label(painter, "DEAD END", vertex.x, vertex.y + offset * 0.8, "text.muted")


def paint_shortcut_text(painter: Painter, points: list[Point]) -> None:
    start, end = points[0], points[-1]
    angle = math.degrees(math.atan2(end[1] - start[1], end[0] - start[0]))

    # Keep the text upright whichever way the road runs.
    if angle > 90 or angle < -90:
        angle += 180

    size = max(painter.config["min_paint_size"], painter.size(painter.config["paint_size"]))
    label = painter.theme.text("SHORTCUT", "display_bold", size, "road.paint")
    rotated = pygame.transform.rotate(label, -angle)

    middle = painter.point((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    painter.surface.blit(rotated, rotated.get_rect(center=middle))


def paint_chevron(painter: Painter, points: list[Point]) -> None:
    start, end = points[0], points[-1]
    length = math.dist(start, end) or 1.0
    forward = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
    normal = unit_normal(start, end)

    tip = ((start[0] + end[0]) / 2 + forward[0] * 5, (start[1] + end[1]) / 2 + forward[1] * 5)
    back_x = tip[0] - forward[0] * 8
    back_y = tip[1] - forward[1] * 8

    wing_one = painter.point(back_x + normal[0] * 5, back_y + normal[1] * 5)
    wing_two = painter.point(back_x - normal[0] * 5, back_y - normal[1] * 5)
    pygame.draw.lines(
        painter.surface,
        painter.theme["road.paint"],
        False,
        [wing_one, painter.point(*tip), wing_two],
        painter.size(2),
    )


def paint_markings(painter: Painter, graph: Graph) -> None:
    for edge in graph.edges.values():
        points = edge_points(graph, edge)

        if edge.is_shortcut:
            paint_shortcut_text(painter, points)
        elif edge.directed:
            paint_chevron(painter, points)

    for vertex in graph.vertices.values():
        paint_vertex_marking(painter, graph, vertex)
