"""Sound and visual effects for one race: the VFX and SFX directors, engine loops,
where each effect happens, and the oil and speed-limit paint on the roads."""

import math
import random
from typing import Any

import pygame

from srace.core.track_io import Track
from srace.engine.bus import EventBus, GameEvent
from srace.engine.race_state import RaceSnapshot
from srace.fx.engine_sound import EngineSounds
from srace.fx.sfx_director import SFXDirector
from srace.fx.vfx import VFXDirector
from srace.ui.camera import Camera
from srace.ui.race_view import CarPose, RaceView


class RaceEffects:
    def __init__(self, app, bus: EventBus, track: Track, camera: Camera, seed: int) -> None:
        self.track = track
        self.camera = camera
        self.layout: dict[str, Any] = app.config["racing"]
        self.rng = random.Random(seed)
        self.poses: dict[int, CarPose] = {}

        self.vfx = VFXDirector(bus, app.theme, camera, app.settings, self.rng, self.locate)
        self.sfx = SFXDirector(bus, app.sound, 0, self.locate_sound)
        self.engine_sounds = EngineSounds(app.sound)

    def locate(self, event: GameEvent) -> tuple[float, float] | None:
        """World position for an effect: its vertex, its road's middle, or the racer's car."""
        graph = self.track.graph
        if "vertex_id" in event.payload:
            vertex = graph.vertices[event.payload["vertex_id"]]
            return vertex.x, vertex.y

        if "edge_id" in event.payload:
            edge = graph.edges[event.payload["edge_id"]]
            start, end = graph.vertices[edge.u], graph.vertices[edge.v]
            return (start.x + end.x) / 2, (start.y + end.y) / 2

        pose = self.poses.get(event.racer_id) if event.racer_id is not None else None
        return None if pose is None else (pose.x, pose.y)

    def locate_sound(self, racer_id: int) -> tuple[float, float, float] | None:
        """Screen x, screen width and distance from the camera centre, for stereo panning."""
        pose = self.poses.get(racer_id)
        if pose is None:
            return None

        screen_x, screen_y = self.camera.world_to_screen(pose.x, pose.y)
        center = (self.camera.width / 2, self.camera.height / 2)

        return screen_x, self.camera.width, math.dist((screen_x, screen_y), center)

    def update(self, dt: float, snapshot: RaceSnapshot, is_paused: bool) -> None:
        self.vfx.update(dt)
        self.sfx.update(dt)
        self.camera.update(dt, self.rng)

        for index, racer in enumerate(snapshot.racers):
            is_moving = racer.edge_id is not None and not is_paused
            fraction = self.layout["engine_cruise_fraction"] if is_moving else 0.0
            if racer.is_nitro_on and is_moving:
                fraction = 1.0

            self.engine_sounds.update_car(index, fraction, racer.is_player)

    def countdown_beep(self, is_go: bool) -> None:
        self.sfx.countdown_beep(is_go)

    def stop(self) -> None:
        self.engine_sounds.stop_all()

    def draw_road(self, surface: pygame.Surface, view: RaceView) -> None:
        """Oil blobs and painted speed limits for the effects still running."""
        for effect in self.vfx.road_effects():
            payload = effect.event.payload
            if "edge_id" not in payload:
                continue

            if effect.name == "oil":
                view.draw_oil(surface, self.camera, payload["edge_id"], effect.elapsed)
            elif effect.name == "speed_limit":
                pulse = 0.0
                if effect.is_pulsing:
                    pulse = 0.5 + 0.5 * math.sin(effect.elapsed * math.tau)

                view.draw_limit(surface, self.camera, payload["edge_id"], payload["value"], pulse)
