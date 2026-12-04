"""Horizontal slider: a thin rule with an accent fill and the value as text."""

from collections.abc import Callable
from typing import Any

import pygame

from srace.ui.theme import Theme
from srace.ui.widgets.base import Widget


class Slider(Widget):
    def __init__(
        self,
        theme: Theme,
        config: dict[str, Any],
        position: tuple[int, int],
        label: str,
        value_range: tuple[float, float, float],
        value: float,
        on_change: Callable[[float], None],
    ) -> None:
        """value_range is (minimum, maximum, step)."""
        super().__init__(theme, config, position)
        self.label = label
        self.minimum, self.maximum, self.step = value_range

        self.value = value
        self.on_change = on_change
        self.is_dragging = False

        self.rect.size = (config["slider_width"], config["row_height"])

    def track_rect(self) -> pygame.Rect:
        return pygame.Rect(self.rect.left, self.rect.bottom - 6, self.rect.width, 2)

    def set_value(self, value: float) -> None:
        steps = round((value - self.minimum) / self.step)
        snapped = self.minimum + steps * self.step
        snapped = round(max(self.minimum, min(self.maximum, snapped)), 6)

        if snapped != self.value:
            self.value = snapped
            self.on_change(snapped)

    def value_at(self, x: int) -> float:
        fraction = (x - self.rect.left) / max(self.rect.width, 1)
        return self.minimum + fraction * (self.maximum - self.minimum)

    def handle_event(self, event: pygame.event.Event) -> bool:
        super().handle_event(event)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.is_dragging = self.rect.collidepoint(event.pos)
        if event.type == pygame.MOUSEBUTTONUP:
            self.is_dragging = False

        if self.is_dragging and event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION):
            self.set_value(self.value_at(event.pos[0]))
            return True

        if event.type == pygame.KEYDOWN and self.is_focused:
            return self.handle_key(event.key)

        return False

    def handle_key(self, key: int) -> bool:
        if key == pygame.K_LEFT:
            self.set_value(self.value - self.step)
            return True

        if key == pygame.K_RIGHT:
            self.set_value(self.value + self.step)
            return True

        return False

    def draw(self, surface: pygame.Surface) -> None:
        token = "text" if self.is_active() else "text.muted"
        text = f"{self.label.upper()}  {self.value:g}"
        surface.blit(self.theme.text(text, "display", self.config["label_size"], token), self.rect)

        track = self.track_rect()
        pygame.draw.rect(surface, self.theme["hud.rule"], track)

        fraction = (self.value - self.minimum) / max(self.maximum - self.minimum, 1e-9)
        filled = pygame.Rect(track.left, track.top, round(track.width * fraction), track.height)
        pygame.draw.rect(surface, self.theme["accent"], filled)
