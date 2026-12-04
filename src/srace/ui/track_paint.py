"""Painting helpers for the static track surface: ground, scenery, roads and road markings.
Everything is flat tonal shapes in theme tokens, drawn once per theme and zoom level."""

import math
import random
from dataclasses import dataclass
from typing import Any

import pygame

from srace.core.graph import Edge, Graph, VertexType
from srace.ui.theme import Theme

Point = tuple[float, float]


@dataclass(slots=True)
class Painter:
    surface: pygame.Surface
    theme: Theme
    zoom: float
    origin: Point
    config: dict[str, Any]

    def point(self, x: float, y: float) -> tuple[int, int]:
        local_x = (x - self.origin[0]) * self.zoom
        local_y = (y - self.origin[1]) * self.zoom

        return round(local_x), round(local_y)

    def size(self, world_size: float) -> int:
        return max(1, round(world_size * self.zoom))


def edge_points(graph: Graph, edge: Edge) -> list[Point]:
    if len(edge.polyline) >= 2:
        return list(edge.polyline)

    start = graph.vertices[edge.u]
    end = graph.vertices[edge.v]

    return [(start.x, start.y), (end.x, end.y)]


def draw_alpha_circle(surface: pygame.Surface, color: pygame.Color, center, radius: int) -> None:
    patch = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
    pygame.draw.circle(patch, color, (radius, radius), radius)

    surface.blit(patch, (center[0] - radius, center[1] - radius))


def convex_hull(points: list[Point]) -> list[Point]:
    """Monotone chain hull, used for the tonal infield under the circuit."""
    ordered = sorted(set(points))
    if len(ordered) < 3:
        return ordered

    lower = half_hull(ordered)
    upper = half_hull(list(reversed(ordered)))

    return lower[:-1] + upper[:-1]


def half_hull(points: list[Point]) -> list[Point]:
    hull: list[Point] = []

    for point in points:
        while len(hull) >= 2 and turn(hull[-2], hull[-1], point) <= 0:
            hull.pop()

        hull.append(point)

    return hull


def turn(first: Point, second: Point, third: Point) -> float:
    return (second[0] - first[0]) * (third[1] - first[1]) - (second[1] - first[1]) * (
        third[0] - first[0]
    )


def paint_ground(painter: Painter, graph: Graph, rng: random.Random) -> None:
    painter.surface.fill(painter.theme["bg.base"])

    vertex_points = []
    for vertex in graph.vertices.values():
        if vertex.type != VertexType.DEAD_END:
            vertex_points.append((vertex.x, vertex.y))

    paint_contours(painter, vertex_points, rng)

    hull = convex_hull(vertex_points)
    if len(hull) >= 3:
        hull_on_surface = [painter.point(x, y) for x, y in hull]
        pygame.draw.polygon(painter.surface, painter.theme["bg.infield"], hull_on_surface)


def paint_contours(painter: Painter, points: list[Point], rng: random.Random) -> None:
    # Wobbly rings around the circuit centre read as terrain without competing with roads.
    center_x = sum(point[0] for point in points) / len(points)
    center_y = sum(point[1] for point in points) / len(points)

    count = painter.config["contour_count"]
    for ring in range(1, count + 1):
        radius = ring * 140.0
        phase = rng.uniform(0, math.tau)

        ring_points = []
        for step in range(48):
            angle = step / 48 * math.tau
            wobble = 1.0 + 0.08 * math.sin(3 * angle + phase)
            x = center_x + math.cos(angle) * radius * wobble * 1.3
            ring_points.append(painter.point(x, center_y + math.sin(angle) * radius * wobble))

        pygame.draw.lines(painter.surface, painter.theme["bg.contour"], True, ring_points, 1)


def is_side_road(graph: Graph, edge: Edge) -> bool:
    end_types = (graph.vertices[edge.u].type, graph.vertices[edge.v].type)

    return VertexType.DEAD_END in end_types


def paint_roads(painter: Painter, graph: Graph) -> None:
    for edge in graph.edges.values():
        token = "road.asphalt"
        width = painter.config["road_width"]

        if is_side_road(graph, edge):
            token = "road.asphalt.side"
            width = painter.config["side_road_width"]

        paint_polyline(painter, edge_points(graph, edge), painter.theme[token], width)


def paint_polyline(painter: Painter, points: list[Point], color, world_width: float) -> None:
    surface_points = [painter.point(x, y) for x, y in points]
    width = painter.size(world_width)

    pygame.draw.lines(painter.surface, color, False, surface_points, width)

    # Round caps and joins so corners never show gaps.
    for point in surface_points:
        pygame.draw.circle(painter.surface, color, point, width // 2)


def paint_lamps(painter: Painter, graph: Graph) -> None:
    if not painter.theme.is_drawn("bg.lamp"):
        return

    spacing = painter.config["lamp_spacing"]
    pool_radius = painter.size(painter.config["lamp_pool_radius"])
    offset = painter.config["road_width"]

    # Lamps sit on one side of each road only, so the light pools stay sparse.
    for edge in graph.edges.values():
        points = edge_points(graph, edge)
        start, end = points[0], points[-1]
        length = math.dist(start, end)

        lamp_count = int(length // spacing)
        for index in range(1, lamp_count + 1):
            t = index / (lamp_count + 1)
            normal = unit_normal(start, end)
            x = start[0] + (end[0] - start[0]) * t + normal[0] * offset
            y = start[1] + (end[1] - start[1]) * t + normal[1] * offset

            center = painter.point(x, y)
            draw_alpha_circle(painter.surface, painter.theme["bg.lamp.pool"], center, pool_radius)
            pygame.draw.circle(painter.surface, painter.theme["bg.lamp"], center, painter.size(2))


def paint_trees(painter: Painter, graph: Graph, rng: random.Random) -> None:
    if not painter.theme.is_drawn("bg.tree"):
        return

    width, height = painter.surface.get_size()
    clearance = painter.config["road_width"] * 2.5

    for _ in range(painter.config["tree_cluster_count"]):
        x = painter.origin[0] + rng.uniform(0, width / painter.zoom)
        y = painter.origin[1] + rng.uniform(0, height / painter.zoom)

        if distance_to_nearest_road(graph, x, y) < clearance:
            continue

        for _ in range(rng.randint(3, 6)):
            tree_x = x + rng.uniform(-30, 30)
            tree_y = y + rng.uniform(-30, 30)
            radius = painter.size(rng.uniform(8, 14))

            shadow = painter.point(tree_x + 3, tree_y + 3)
            draw_alpha_circle(painter.surface, painter.theme["bg.tree.shadow"], shadow, radius)
            pygame.draw.circle(
                painter.surface, painter.theme["bg.tree"], painter.point(tree_x, tree_y), radius
            )


def distance_to_nearest_road(graph: Graph, x: float, y: float) -> float:
    nearest = math.inf

    for edge in graph.edges.values():
        points = edge_points(graph, edge)

        for index in range(len(points) - 1):
            gap = distance_to_segment((x, y), points[index], points[index + 1])
            nearest = min(nearest, gap)

    return nearest


def distance_to_segment(point: Point, start: Point, end: Point) -> float:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length_squared = dx * dx + dy * dy

    if length_squared == 0:
        return math.dist(point, start)

    t = ((point[0] - start[0]) * dx + (point[1] - start[1]) * dy) / length_squared
    t = max(0.0, min(1.0, t))

    return math.dist(point, (start[0] + t * dx, start[1] + t * dy))


def unit_normal(start: Point, end: Point) -> Point:
    dx = end[0] - start[0]
    dy = end[1] - start[1]
    length = math.hypot(dx, dy) or 1.0

    return -dy / length, dx / length
