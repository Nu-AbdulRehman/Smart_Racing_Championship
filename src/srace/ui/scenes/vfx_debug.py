"""Effects debug screen: each key publishes one catalogue event on a local bus.
Shows every effect on a real track without running a race."""

import random

import pygame

from srace.core.track_io import Track
from srace.engine.bus import EventBus, GameEvent
from srace.fx.vfx import CATALOGUE, VFXDirector
from srace.ui.camera import Camera
from srace.ui.scenes.base import Scene
from srace.ui.track_renderer import TrackRenderer

EVENT_KEYS = "1234567890qwertyuiop"


def locate_on_track(track: Track):
    """Position of an event from its vertex_id or edge_id payload."""
    graph = track.graph

    def locate(event: GameEvent):
        if "vertex_id" in event.payload:
            vertex = graph.vertices[event.payload["vertex_id"]]
            return vertex.x, vertex.y

        if "edge_id" in event.payload:
            edge = graph.edges[event.payload["edge_id"]]
            start, end = graph.vertices[edge.u], graph.vertices[edge.v]
            return (start.x + end.x) / 2, (start.y + end.y) / 2

        return None

    return locate


class VFXDebugScene(Scene):
    def __init__(self, app, track: Track) -> None:
        super().__init__(app)
        self.track = track
        self.renderer = TrackRenderer(track, app.theme, app.config["track"])

        self.camera = Camera(app.config["camera"], app.screen.get_size())
        self.camera.fit(*self.renderer.bounds)
        self.rng = random.Random(track.seed)

        self.bus = EventBus()
        self.vfx = VFXDirector(
            self.bus, app.theme, self.camera, app.settings, self.rng, locate_on_track(track)
        )
        self.kinds = list(CATALOGUE)
        self.clock = 0.0

    def publish(self, index: int) -> None:
        vertex_ids = list(self.track.graph.vertices)
        edge_ids = list(self.track.graph.edges)

        payload = {
            "vertex_id": vertex_ids[index % len(vertex_ids)],
            "edge_id": edge_ids[index % len(edge_ids)],
            "heading": self.rng.uniform(0, 360),
            "lap": 2,
            "laps": 3,
        }
        self.bus.publish(GameEvent(self.kinds[index], self.clock, racer_id=0, payload=payload))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return

        if event.key == pygame.K_ESCAPE:
            self.app.pop()
        elif event.key == pygame.K_t:
            self.app.switch_theme(self.app.theme.toggled_name())
        elif event.key == pygame.K_m:
            self.app.settings["reduced_motion"] = not self.app.settings["reduced_motion"]

        elif event.unicode and event.unicode in EVENT_KEYS:
            index = EVENT_KEYS.index(event.unicode)
            if index < len(self.kinds):
                self.publish(index)

    def update(self, dt: float) -> None:
        self.clock += dt
        self.vfx.update(dt)
        self.camera.update(dt, self.rng)

    def draw(self, surface: pygame.Surface) -> None:
        self.renderer.draw(surface, self.camera)
        self.vfx.draw_world(surface, self.camera)
        self.vfx.draw_screen(surface)

        self.draw_legend(surface)

    def draw_legend(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        top = 80

        for key, kind in zip(EVENT_KEYS, self.kinds, strict=False):
            line = theme.text(f"{key.upper()}  {kind.name}", "display", 14, "text.muted")
            surface.blit(line, (24, top))
            top += 18

        names = []
        for effect in self.vfx.effects:
            names.append(effect.name)

        motion = "REDUCED" if self.app.settings["reduced_motion"] else "FULL"
        status = f"ACTIVE  {', '.join(names) or '-'}   MOTION {motion}"
        surface.blit(theme.text(status, "body", 13, "text"), (24, surface.get_height() - 60))

        hint = "KEYS PUBLISH EVENTS   T THEME   M REDUCED MOTION   ESC BACK"
        surface.blit(theme.text(hint, "body", 13, "text.muted"), (24, surface.get_height() - 36))
