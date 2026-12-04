"""Explorer effects: road closures and route changes go out as bus events on a local bus,
so the shared effect and sound directors react to them exactly as they do in a race."""

import math
import random
from typing import Any

import pygame

from srace.core.graph import Graph
from srace.engine.bus import EventBus, GameEvent, GameEventType
from srace.fx.sfx_director import SFXDirector
from srace.fx.vfx import VFXDirector
from srace.ui.camera import Camera
from srace.ui.track_paint import edge_points
from srace.ui.track_renderer import midpoint


def edge_locator(graph: Graph):
    """Map position of an event's road, so a closure on screen can shake the camera."""

    def locate(event: GameEvent) -> tuple[float, float] | None:
        if "edge_id" not in event.payload:
            return None

        edge = graph.edges[event.payload["edge_id"]]
        return midpoint(edge_points(graph, edge))

    return locate


class ExplorerEffects:
    def __init__(self, app: Any, graph: Graph, camera: Camera, seed: int) -> None:
        self.bus = EventBus()
        self.clock = 0.0
        self.old_route: list[int] = []

        self.vfx = VFXDirector(
            self.bus, app.theme, camera, app.settings, random.Random(seed), edge_locator(graph)
        )
        self.sounds = SFXDirector(self.bus, app.sound)

    def publish(self, kind: GameEventType, payload: dict[str, Any]) -> None:
        self.bus.publish(GameEvent(kind, self.clock, payload=payload))

    def route_changed(self, before: list[int], after: list[int], label: str) -> bool:
        """Publishes a reroute only when the route really changed, and says whether it did."""
        if before == after:
            return False

        self.old_route = before
        self.publish(GameEventType.REROUTE, {"label": label})
        return True

    def road_toggled(self, edge_id: int, is_blocked: bool) -> None:
        kind = GameEventType.ROAD_CLEARED
        if is_blocked:
            kind = GameEventType.ROAD_BLOCKED

        self.publish(kind, {"edge_id": edge_id})

    def redraw_fraction(self) -> float:
        """Share of the new route drawn so far, from the source forward; 1 when settled."""
        redraws = self.vfx.active("route_redraw")
        if not redraws or self.vfx.is_reduced_motion:
            return 1.0

        effect = redraws[-1]
        return min(1.0, effect.elapsed / effect.duration)

    def update(self, dt: float) -> None:
        self.clock += dt
        self.vfx.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        self.vfx.draw_screen(surface)


def route_part(edge_ids: list[int], fraction: float) -> list[int]:
    if fraction >= 1.0:
        return edge_ids

    shown = math.ceil(len(edge_ids) * fraction)
    return edge_ids[:shown]
