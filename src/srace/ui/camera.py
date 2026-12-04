"""World-to-screen camera with smooth follow, look-ahead, stepped zoom and trauma shake.
Zoom snaps to fixed steps so the cached track surface always matches the camera."""

import math
import random
from typing import Any


class Camera:
    def __init__(self, config: dict[str, Any], viewport: tuple[int, int]) -> None:
        self.follow_lerp = config["follow_lerp"]
        self.look_ahead = config["look_ahead"]
        self.min_zoom = config["min_zoom"]
        self.max_zoom = config["max_zoom"]

        self.zoom_step = config["zoom_cache_step"]
        self.shake_max_offset = config["shake_max_offset"]
        self.shake_decay = config["shake_decay"]

        self.width, self.height = viewport
        self.x = 0.0
        self.y = 0.0
        self.zoom = 1.0

        self.trauma = 0.0
        self.shake_x = 0.0
        self.shake_y = 0.0

    def resize(self, viewport: tuple[int, int]) -> None:
        self.width, self.height = viewport

    def world_to_screen(self, x: float, y: float) -> tuple[float, float]:
        screen_x = (x - self.x) * self.zoom + self.width / 2 + self.shake_x
        screen_y = (y - self.y) * self.zoom + self.height / 2 + self.shake_y

        return screen_x, screen_y

    def screen_to_world(self, screen_x: float, screen_y: float) -> tuple[float, float]:
        x = (screen_x - self.width / 2 - self.shake_x) / self.zoom + self.x
        y = (screen_y - self.height / 2 - self.shake_y) / self.zoom + self.y

        return x, y

    def snap_zoom(self, zoom: float) -> float:
        clamped = max(self.min_zoom, min(self.max_zoom, zoom))
        steps = round(clamped / self.zoom_step)

        return round(steps * self.zoom_step, 4)

    def set_zoom(self, zoom: float, anchor: tuple[float, float] | None = None) -> None:
        """Change zoom while the world point under `anchor` (screen) stays where it is."""
        if anchor is None:
            anchor = (self.width / 2, self.height / 2)

        world_before = self.screen_to_world(*anchor)
        self.zoom = self.snap_zoom(zoom)
        world_after = self.screen_to_world(*anchor)

        self.x += world_before[0] - world_after[0]
        self.y += world_before[1] - world_after[1]

    def zoom_in(self, anchor: tuple[float, float] | None = None) -> None:
        self.set_zoom(self.zoom + self.zoom_step, anchor)

    def zoom_out(self, anchor: tuple[float, float] | None = None) -> None:
        self.set_zoom(self.zoom - self.zoom_step, anchor)

    def pan_screen(self, dx: float, dy: float) -> None:
        self.x -= dx / self.zoom
        self.y -= dy / self.zoom

    def center_on(self, x: float, y: float) -> None:
        self.x = x
        self.y = y

    def fit(self, left: float, top: float, right: float, bottom: float) -> None:
        zoom_x = self.width / max(right - left, 1)
        zoom_y = self.height / max(bottom - top, 1)

        # Round down so the whole rectangle stays visible after snapping.
        fitting = max(self.min_zoom, min(zoom_x, zoom_y))
        self.zoom = self.snap_zoom(math.floor(fitting / self.zoom_step) * self.zoom_step)
        self.center_on((left + right) / 2, (top + bottom) / 2)

    def follow(self, x: float, y: float, heading_x: float = 0.0, heading_y: float = 0.0) -> None:
        """Ease toward a point a little ahead of the target in its direction of travel."""
        length = math.hypot(heading_x, heading_y)
        if length > 0:
            x += heading_x / length * self.look_ahead
            y += heading_y / length * self.look_ahead

        self.x += (x - self.x) * self.follow_lerp
        self.y += (y - self.y) * self.follow_lerp

    def add_trauma(self, amount: float) -> None:
        self.trauma = min(1.0, self.trauma + amount)

    def update(self, dt: float, rng: random.Random) -> None:
        self.trauma = max(0.0, self.trauma - self.shake_decay * dt)

        strength = self.shake_max_offset * self.trauma * self.trauma
        self.shake_x = strength * rng.uniform(-1.0, 1.0)
        self.shake_y = strength * rng.uniform(-1.0, 1.0)
