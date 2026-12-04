"""World drawing for the Racing screen: car positions on roads, cars, tags, oil and limits,
and the numbered exit arrows. It reads snapshots and effect records and changes nothing."""

import math
from dataclasses import dataclass
from typing import Any

import pygame

from srace.core.graph import Graph
from srace.core.models import RacerStatus
from srace.engine.race_state import RacerSnapshot
from srace.ui.camera import Camera
from srace.ui.theme import Theme
from srace.ui.track_paint import Point, edge_points


@dataclass(slots=True, frozen=True)
class CarPose:
    x: float
    y: float
    heading: float


@dataclass(slots=True, frozen=True)
class ExitArrow:
    edge_id: int
    number: int
    tip: tuple[float, float]


def point_along(points: list[Point], fraction: float) -> tuple[Point, Point]:
    """The point a fraction of the way along a polyline, and the direction of that segment."""
    lengths = []
    for index in range(len(points) - 1):
        lengths.append(math.dist(points[index], points[index + 1]))

    distance_left = max(0.0, min(1.0, fraction)) * sum(lengths)
    for index, length in enumerate(lengths):
        start, end = points[index], points[index + 1]
        direction = (end[0] - start[0], end[1] - start[1])

        if distance_left <= length or index == len(lengths) - 1:
            t = distance_left / length if length > 0 else 0.0
            return (start[0] + direction[0] * t, start[1] + direction[1] * t), direction

        distance_left -= length

    return points[0], (0.0, 0.0)


def points_from(graph: Graph, edge_id: int, vertex_id: int) -> list[Point]:
    """The road's polyline in the direction of travel away from vertex_id."""
    edge = graph.edges[edge_id]
    points = edge_points(graph, edge)

    if vertex_id == edge.u:
        return points

    return list(reversed(points))


def car_pose(graph: Graph, racer: RacerSnapshot, last_heading: float) -> CarPose:
    if racer.edge_id is None:
        vertex = graph.vertices[racer.vertex_id]
        return CarPose(vertex.x, vertex.y, last_heading)

    points = points_from(graph, racer.edge_id, racer.vertex_id)
    (x, y), direction = point_along(points, racer.edge_progress)

    heading = last_heading
    if direction != (0.0, 0.0):
        heading = math.degrees(math.atan2(direction[1], direction[0]))

    return CarPose(x, y, heading)


def car_token(racer: RacerSnapshot) -> str:
    if racer.is_player:
        return "racer.player"

    return f"racer.ai{racer.racer_id}"


def rotated(center: Point, heading: float, offsets: list[Point]) -> list[Point]:
    angle = math.radians(heading)
    cos_a, sin_a = math.cos(angle), math.sin(angle)

    corners = []
    for forward, side in offsets:
        corners.append((center[0] + forward * cos_a - side * sin_a,
                        center[1] + forward * sin_a + side * cos_a))  # fmt: skip

    return corners


def with_alpha(color: pygame.Color, alpha: int) -> tuple[int, int, int, int]:
    return color.r, color.g, color.b, min(color.a, alpha)


class RaceView:
    """Draws the moving parts of a race; remembers each car's last heading between frames."""

    def __init__(self, graph: Graph, theme: Theme, layout: dict[str, Any]) -> None:
        self.graph = graph
        self.theme = theme
        self.layout = layout
        self.headings: dict[int, float] = {}

    def poses(self, racers: tuple[RacerSnapshot, ...]) -> dict[int, CarPose]:
        found = {}

        for racer in racers:
            pose = car_pose(self.graph, racer, self.headings.get(racer.racer_id, 0.0))
            self.headings[racer.racer_id] = pose.heading
            found[racer.racer_id] = pose

        return found

    def draw_cars(self, surface, camera: Camera, racers, poses: dict[int, CarPose]) -> None:
        """Beams or shadows first, then the cars, player last so it is always on top."""
        overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        ordered = sorted(racers, key=player_last)

        for racer in ordered:
            self.draw_light(overlay, camera, poses[racer.racer_id], racer)

        for racer in ordered:
            self.draw_body(overlay, camera, poses[racer.racer_id], racer)

        surface.blit(overlay, (0, 0))

    def draw_light(self, overlay, camera: Camera, pose: CarPose, racer: RacerSnapshot) -> None:
        if racer.status in (RacerStatus.DNF, RacerStatus.FINISHED):
            return

        zoom = camera.zoom
        center = camera.world_to_screen(pose.x, pose.y)
        half = self.layout["car_length"] / 2 * zoom

        if self.theme.is_drawn("car.light"):
            reach = self.layout["beam_length"] * zoom
            spread = self.layout["beam_spread"] * zoom
            beam = rotated(center, pose.heading, [(half, 0.0), (reach, -spread), (reach, spread)])
            pygame.draw.polygon(overlay, self.theme["car.light"], beam)

        if self.theme.is_drawn("car.shadow"):
            offset = self.layout["shadow_offset"] * zoom
            shifted = (center[0] + offset, center[1] + offset)
            pygame.draw.polygon(overlay, self.theme["car.shadow"], self.body(shifted, pose, zoom))

    def body(self, center: Point, pose: CarPose, zoom: float) -> list[Point]:
        half_length = self.layout["car_length"] / 2 * zoom
        half_width = self.layout["car_width"] / 2 * zoom
        offsets = [(half_length, -half_width), (half_length, half_width),
                   (-half_length, half_width), (-half_length, -half_width)]  # fmt: skip

        return rotated(center, pose.heading, offsets)

    def draw_body(self, overlay, camera: Camera, pose: CarPose, racer: RacerSnapshot) -> None:
        alpha = self.layout["dnf_alpha"] if racer.status == RacerStatus.DNF else 255
        center = camera.world_to_screen(pose.x, pose.y)
        corners = self.body(center, pose, camera.zoom)

        pygame.draw.polygon(overlay, with_alpha(self.theme[car_token(racer)], alpha), corners)
        if racer.racer_id == 3:
            pygame.draw.polygon(overlay, with_alpha(self.theme["text"], alpha), corners, 1)

    def draw_tags(self, surface, camera: Camera, racers, poses, is_finished: bool) -> None:
        """Number tags on opponents, DNF tags, and finishing positions once the race ends."""
        for racer in racers:
            text = tag_text(racer, is_finished)
            if text is None:
                continue

            pose = poses[racer.racer_id]
            x, y = camera.world_to_screen(pose.x, pose.y)
            label = self.theme.text(text, "display_bold", self.layout["tag_size"], "text")

            above = (round(x), round(y - self.layout["tag_offset"] * camera.zoom))
            surface.blit(label, label.get_rect(midbottom=above))

    def draw_oil(self, surface, camera: Camera, edge_id: int, elapsed: float) -> None:
        points = edge_points(self.graph, self.graph.edges[edge_id])
        (x, y), _ = point_along(points, 0.5)

        grow = min(1.0, elapsed / self.layout["oil_grow_seconds"])
        radius = round(self.layout["oil_radius"] * camera.zoom * grow)
        pygame.draw.circle(surface, self.theme["oil"], camera.world_to_screen(x, y), radius)

    def draw_limit(self, surface, camera: Camera, edge_id: int, value: float, pulse: float):
        """Painted speed limit with a bar above and below it; pulse in 0..1 swells it."""
        points = edge_points(self.graph, self.graph.edges[edge_id])
        (x, y), _ = point_along(points, 0.5)

        size = round(self.layout["limit_size"] * (1.0 + 0.1 * pulse))
        label = self.theme.text(str(round(value)), "display_bold", size, "road.paint")
        rect = label.get_rect(center=camera.world_to_screen(x, y))

        surface.blit(label, rect)
        for bar_y in (rect.top - 2, rect.bottom + 1):
            pygame.draw.line(surface, self.theme["road.paint"], (rect.left, bar_y),
                             (rect.right, bar_y), 2)  # fmt: skip

    def exit_arrows(self, camera: Camera, vertex_id: int, exits: list[int]) -> list[ExitArrow]:
        """Screen tips of the numbered arrows, one per exit, pointing down each road."""
        vertex = self.graph.vertices[vertex_id]
        arrows = []

        for number, edge_id in enumerate(exits, start=1):
            direction = first_direction(points_from(self.graph, edge_id, vertex_id))

            reach = self.layout["arrow_length"]
            tip = (vertex.x + direction[0] * reach, vertex.y + direction[1] * reach)
            arrows.append(ExitArrow(edge_id, number, camera.world_to_screen(*tip)))

        return arrows

    def draw_arrows(self, surface, camera: Camera, vertex_id: int, arrows: list[ExitArrow]):
        vertex = self.graph.vertices[vertex_id]
        base = camera.world_to_screen(vertex.x, vertex.y)
        size = self.layout["arrow_label_size"]

        for arrow in arrows:
            start = toward(base, arrow.tip, self.layout["arrow_gap"] * camera.zoom)
            pygame.draw.line(surface, self.theme["accent"], start, arrow.tip, 3)
            pygame.draw.circle(surface, self.theme["accent"], arrow.tip, 4)

            label = self.theme.text(str(arrow.number), "display_bold", size, "accent")
            beyond = toward(arrow.tip, base, -size * 0.8)
            surface.blit(label, label.get_rect(center=(round(beyond[0]), round(beyond[1]))))


def first_direction(points: list[Point]) -> Point:
    start, end = points[0], points[1]
    length = math.dist(start, end) or 1.0

    return (end[0] - start[0]) / length, (end[1] - start[1]) / length


def toward(start: Point, end: Point, distance: float) -> Point:
    """A point `distance` from start in the direction of end (negative goes away from it)."""
    length = math.dist(start, end) or 1.0
    t = distance / length

    return start[0] + (end[0] - start[0]) * t, start[1] + (end[1] - start[1]) * t


def player_last(racer: RacerSnapshot) -> tuple[bool, int]:
    return racer.is_player, racer.racer_id


def tag_text(racer: RacerSnapshot, is_finished: bool) -> str | None:
    if racer.status == RacerStatus.DNF:
        return "DNF"

    if is_finished or racer.status == RacerStatus.FINISHED:
        return f"P{racer.position}"

    if racer.is_player:
        return None

    return str(racer.racer_id)
