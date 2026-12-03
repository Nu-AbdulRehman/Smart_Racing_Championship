"""Text button with an accent underline that grows on hover or focus."""

from collections.abc import Callable
from typing import Any

import pygame

from srace.ui.theme import Theme
from srace.ui.widgets.base import Widget


class Button(Widget):
    def __init__(
        self,
        theme: Theme,
        config: dict[str, Any],
        position: tuple[int, int],
        text: str,
        on_click: Callable[[], None],
        size: int | None = None,
    ) -> None:
        super().__init__(theme, config, position)
        self.text = text
        self.on_click = on_click
        self.size = size or config["button_size"]

        self.underline = 0.0
        self.rect.size = self.label().get_size()

    def label(self) -> pygame.Surface:
        token = "text" if self.is_active() else "text.muted"
        return self.theme.text(self.text.upper(), "display", self.size, token)

    def handle_event(self, event: pygame.event.Event) -> bool:
        super().handle_event(event)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.on_click()
                return True

        if event.type == pygame.KEYDOWN and self.is_focused:
            if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.on_click()
                return True

        return False

    def update(self, dt: float) -> None:
        speed = dt / self.config["underline_grow_seconds"]

        if self.is_active():
            self.underline = min(1.0, self.underline + speed)
        else:
            self.underline = max(0.0, self.underline - speed)

    def draw(self, surface: pygame.Surface) -> None:
        label = self.label()
        self.rect.size = label.get_size()
        surface.blit(label, self.rect.topleft)

        if self.underline > 0:
            width = round(self.rect.width * self.underline)
            start = (self.rect.left, self.rect.bottom)
            pygame.draw.line(surface, self.theme["accent"], start, (start[0] + width, start[1]), 2)
