"""Draws a track: a cached static surface per zoom level, then dynamic overlays each frame.
The cache rebuilds only when the theme switches or a caller invalidates it."""

import math
import random
from typing import Any

import pygame

from srace.core.graph import EdgeStatus, Graph
from srace.core.track_io import Track
from srace.ui.camera import Camera
from srace.ui.theme import Theme
from srace.ui.track_markings import paint_markings
from srace.ui.track_paint import (
    Painter,
    Point,
    edge_points,
    paint_ground,
    paint_lamps,
    paint_roads,
    paint_trees,
)

MAX_CACHED_ZOOMS = 4


def world_bounds(graph: Graph, margin: float) -> tuple[float, float, float, float]:
    xs = []
    ys = []
    for vertex in graph.vertices.values():
        xs.append(vertex.x)
        ys.append(vertex.y)

    for edge in graph.edges.values():
        for x, y in edge.polyline:
            xs.append(x)
            ys.append(y)

    return min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin


def dots_along(points: list[Point], spacing: float, offset: float = 0.0) -> list[Point]:
    """Evenly spaced points along a polyline; a growing offset makes the dots travel."""
    dots = []
    carried = offset % spacing

    for index in range(len(points) - 1):
        start, end = points[index], points[index + 1]
        length = math.dist(start, end)
        distance = carried

        while distance < length:
            t = distance / length
            dots.append((start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t))
            distance += spacing

        carried = distance - length

    return dots


class TrackRenderer:
    def __init__(self, track: Track, theme: Theme, config: dict[str, Any]) -> None:
        self.track = track
        self.graph = track.graph
        self.theme = theme
        self.config = config

        self.bounds = world_bounds(self.graph, config["world_margin"])
        self.cache: dict[float, pygame.Surface] = {}
        self.cache_theme_version = theme.version

    def invalidate(self) -> None:
        self.cache.clear()

    def static_surface(self, zoom: float) -> pygame.Surface:
        if self.cache_theme_version != self.theme.version:
            self.invalidate()
            self.cache_theme_version = self.theme.version

        if zoom not in self.cache:
            if len(self.cache) >= MAX_CACHED_ZOOMS:
                self.cache.pop(next(iter(self.cache)))

            self.cache[zoom] = self.build_static(zoom)

        return self.cache[zoom]

    def build_static(self, zoom: float) -> pygame.Surface:
        left, top, right, bottom = self.bounds
        size = (math.ceil((right - left) * zoom), math.ceil((bottom - top) * zoom))
        surface = pygame.Surface(size)

        # Same seed every build, so scenery never jumps when the cache rebuilds.
        rng = random.Random(self.track.seed)
        painter = Painter(surface, self.theme, zoom, (left, top), self.config)
        paint_ground(painter, self.graph, rng)

        paint_lamps(painter, self.graph)
        paint_roads(painter, self.graph)
        paint_trees(painter, self.graph, rng)
        paint_markings(painter, self.graph)

        if pygame.display.get_surface() is not None:
            surface = surface.convert()

        return surface

    def draw(
        self, surface: pygame.Surface, camera: Camera, hatch: dict[int, float] | None = None
    ) -> None:
        """hatch maps a road id to the share of its hatch shown, for roads mid-wipe."""
        static = self.static_surface(camera.zoom)
        origin = camera.world_to_screen(self.bounds[0], self.bounds[1])

        surface.fill(self.theme["bg.base"])
        surface.blit(static, (round(origin[0]), round(origin[1])))

        self.draw_blocked(surface, camera, hatch or {})

    def draw_blocked(
        self, surface: pygame.Surface, camera: Camera, hatch: dict[int, float]
    ) -> None:
        hatched = []
        closed = []
        for edge in self.graph.edges.values():
            is_blocked = edge.status == EdgeStatus.BLOCKED
            fraction = hatch.get(edge.id, 1.0 if is_blocked else 0.0)

            if fraction > 0.0:
                hatched.append((edge_points(self.graph, edge), fraction))
            if is_blocked:
                closed.append(edge_points(self.graph, edge))

        # One shared alpha layer per frame keeps the hatch cheap with several closures.
        if hatched:
            overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
            for points, fraction in hatched:
                self.draw_hatch(overlay, camera, points, fraction)
            surface.blit(overlay, (0, 0))

        for points in closed:
            self.draw_world_label(surface, camera, "CLOSED", midpoint(points), "road.paint")

    def draw_hatch(
        self, overlay: pygame.Surface, camera: Camera, points: list[Point], fraction: float = 1.0
    ) -> None:
        """Diagonal accent strokes along a closed road, from its start up to fraction of it."""
        width = self.config["road_width"] * camera.zoom
        dots = dots_along(points, self.config["hatch_spacing"])
        shown = math.ceil(len(dots) * fraction)

        for x, y in dots[:shown]:
            center = camera.world_to_screen(x, y)
            start = (center[0] - width / 2, center[1] + width / 2)
            end = (center[0] + width / 2, center[1] - width / 2)
            pygame.draw.line(overlay, self.theme["blocked"], start, end, 2)

    def draw_route(self, surface: pygame.Surface, camera: Camera, edge_ids: list[int]) -> None:
        radius = max(1, round(self.config["route_dot_radius"] * camera.zoom))

        for edge_id in edge_ids:
            points = edge_points(self.graph, self.graph.edges[edge_id])

            for x, y in dots_along(points, self.config["route_dot_spacing"]):
                pygame.draw.circle(
                    surface, self.theme["route"], camera.world_to_screen(x, y), radius
                )

    def draw_ring(
        self, surface: pygame.Surface, camera: Camera, vertex_id: int, pulse: float
    ) -> None:
        """Accent ring on the next checkpoint; pulse in 0..1 grows it slightly."""
        vertex = self.graph.vertices[vertex_id]
        radius = (self.config["gate_length"] * 0.6 + 4 * pulse) * camera.zoom

        center = camera.world_to_screen(vertex.x, vertex.y)
        pygame.draw.circle(surface, self.theme["accent"], center, round(radius), 2)

    def draw_world_label(self, surface, camera: Camera, text: str, at: Point, token: str) -> None:
        label = self.theme.text(text, "display_bold", self.config["label_size"], token)
        center = camera.world_to_screen(*at)

        surface.blit(label, label.get_rect(center=(round(center[0]), round(center[1]))))


def midpoint(points: list[Point]) -> Point:
    start, end = points[0], points[-1]

    return (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
