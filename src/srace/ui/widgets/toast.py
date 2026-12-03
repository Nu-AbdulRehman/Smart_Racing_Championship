"""One uppercase message line with an accent underline that fades after a few seconds."""

from typing import Any

import pygame

from srace.ui.theme import Theme


class Toast:
    def __init__(self, theme: Theme, config: dict[str, Any]) -> None:
        self.theme = theme
        self.duration = config["toast_seconds"]
        self.size = config["button_size"]

        self.message = ""
        self.time_left = 0.0

    def show(self, message: str) -> None:
        self.message = message.upper()
        self.time_left = self.duration

    def update(self, dt: float) -> None:
        self.time_left = max(0.0, self.time_left - dt)

    def is_visible(self) -> bool:
        return self.time_left > 0

    def draw(self, surface: pygame.Surface, center_x: int, top: int) -> None:
        if not self.is_visible():
            return

        # Fully visible until the last half second, then fade out.
        alpha = round(255 * min(1.0, self.time_left / 0.5))
        label = self.theme.text(self.message, "display", self.size, "text").copy()
        label.set_alpha(alpha)

        rect = label.get_rect(midtop=(center_x, top))
        surface.blit(label, rect)
        pygame.draw.line(surface, self.theme["accent"], rect.bottomleft, rect.bottomright, 2)
