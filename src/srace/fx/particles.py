"""Pooled particle system: flat rectangles, short lines and diamonds with a hard count cap.
Particles live in preallocated parallel lists; dead ones swap with the last live one."""

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pygame

from srace.ui.theme import Theme

ToScreen = Callable[[float, float], tuple[float, float]]


@dataclass(slots=True, frozen=True)
class EmitterPreset:
    burst: int
    lifetime: float
    speed: float
    spread: float
    drag: float
    size_start: float
    size_end: float
    shape: str
    color_token: str
    alpha_start: int
    alpha_end: int
    gravity: float


def load_presets(raw_emitters: dict[str, dict[str, Any]]) -> dict[str, EmitterPreset]:
    presets = {}
    for name, fields in raw_emitters.items():
        presets[name] = EmitterPreset(**fields)

    return presets


class ParticleSystem:
    def __init__(self, presets: dict[str, EmitterPreset], cap: int, rng: random.Random) -> None:
        self.presets = presets
        self.preset_list = list(presets.values())
        self.preset_index = {name: index for index, name in enumerate(presets)}
        self.rng = rng

        self.cap = cap
        self.alive = 0
        self.overlay: pygame.Surface | None = None
        self.allocate(cap)

    def allocate(self, cap: int) -> None:
        self.x = [0.0] * cap
        self.y = [0.0] * cap
        self.vx = [0.0] * cap
        self.vy = [0.0] * cap

        self.age = [0.0] * cap
        self.life = [1.0] * cap
        self.kind = [0] * cap

    def set_cap(self, cap: int) -> None:
        """Quality change: keep the newest particles that still fit."""
        self.alive = min(self.alive, cap)
        old = (self.x, self.y, self.vx, self.vy, self.age, self.life, self.kind)
        self.cap = cap
        self.allocate(cap)

        for new_list, old_list in zip(self.fields(), old, strict=True):
            new_list[: self.alive] = old_list[: self.alive]

    def fields(self) -> tuple[list, ...]:
        return self.x, self.y, self.vx, self.vy, self.age, self.life, self.kind

    def emit(self, name: str, x: float, y: float, heading: float = 0.0, count: int | None = None):
        """Burst of particles from (x, y); heading in degrees, spread from the preset."""
        preset = self.presets[name]
        kind = self.preset_index[name]
        total = preset.burst if count is None else count

        for _ in range(total):
            if self.alive >= self.cap:
                return

            angle = math.radians(heading + self.rng.uniform(-preset.spread, preset.spread) / 2)
            speed = preset.speed * self.rng.uniform(0.5, 1.0)
            self.spawn(kind, x, y, (math.cos(angle) * speed, math.sin(angle) * speed))

    def spawn(self, kind: int, x: float, y: float, velocity: tuple[float, float]) -> None:
        index = self.alive
        self.x[index], self.y[index] = x, y
        self.vx[index], self.vy[index] = velocity

        self.age[index] = 0.0
        self.life[index] = self.preset_list[kind].lifetime * self.rng.uniform(0.8, 1.0)
        self.kind[index] = kind
        self.alive += 1

    def kill(self, index: int) -> None:
        last = self.alive - 1

        for values in self.fields():
            values[index] = values[last]

        self.alive -= 1

    def update(self, dt: float) -> None:
        index = 0

        while index < self.alive:
            self.age[index] += dt
            if self.age[index] >= self.life[index]:
                self.kill(index)
                continue

            preset = self.preset_list[self.kind[index]]
            keep = max(0.0, 1.0 - preset.drag * dt)
            self.vx[index] *= keep
            self.vy[index] = self.vy[index] * keep + preset.gravity * dt

            self.x[index] += self.vx[index] * dt
            self.y[index] += self.vy[index] * dt
            index += 1

    def clear(self) -> None:
        self.alive = 0

    def draw(self, surface: pygame.Surface, theme: Theme, to_screen: ToScreen | None, zoom: float):
        """Draw onto one shared alpha layer, then blend it in once."""
        if self.alive == 0:
            return

        if self.overlay is None or self.overlay.get_size() != surface.get_size():
            self.overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        self.overlay.fill((0, 0, 0, 0))

        colors = [theme[preset.color_token] for preset in self.preset_list]
        for index in range(self.alive):
            self.draw_one(index, colors, to_screen, zoom)

        surface.blit(self.overlay, (0, 0))

    def draw_one(self, index: int, colors: list, to_screen: ToScreen | None, zoom: float) -> None:
        preset = self.preset_list[self.kind[index]]
        color = colors[self.kind[index]]
        if color is None:
            return

        t = self.age[index] / self.life[index]
        size = max(1.0, (preset.size_start + (preset.size_end - preset.size_start) * t) * zoom)
        alpha = round(preset.alpha_start + (preset.alpha_end - preset.alpha_start) * t)

        x, y = self.x[index], self.y[index]
        if to_screen is not None:
            x, y = to_screen(x, y)

        rgba = (color.r, color.g, color.b, alpha)
        direction = (self.vx[index], self.vy[index])
        draw_shape(self.overlay, preset.shape, rgba, (x, y), size, direction)


def draw_shape(
    overlay: pygame.Surface,
    shape: str,
    rgba: tuple[int, int, int, int],
    center: tuple[float, float],
    size: float,
    direction: tuple[float, float],
) -> None:
    x, y = center

    if shape == "line":
        speed = math.hypot(*direction) or 1.0
        dx = direction[0] / speed * size * 2
        dy = direction[1] / speed * size * 2
        pygame.draw.line(overlay, rgba, (x - dx, y - dy), (x, y), 2)

    elif shape == "diamond":
        corners = [(x, y - size), (x + size, y), (x, y + size), (x - size, y)]
        pygame.draw.polygon(overlay, rgba, corners)

    else:
        half = size / 2
        pygame.draw.rect(overlay, rgba, (x - half, y - half, size, size))
