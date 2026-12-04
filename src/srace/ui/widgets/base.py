"""Shared widget behaviour: a rectangle, hover state and keyboard focus.
Widgets draw as text and thin rules only; no boxes, fills or glows."""

from typing import Any

import pygame

from srace.ui.theme import Theme


class Widget:
    def __init__(self, theme: Theme, config: dict[str, Any], position: tuple[int, int]) -> None:
        self.theme = theme
        self.config = config
        self.rect = pygame.Rect(position, (0, 0))

        self.is_hovered = False
        self.is_focused = False

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Returns True when the widget used the event."""
        if event.type == pygame.MOUSEMOTION:
            self.is_hovered = self.rect.collidepoint(event.pos)

        return False

    def update(self, dt: float) -> None:
        """Advance hover and appear animations."""

    def draw(self, surface: pygame.Surface) -> None:
        """Render the widget."""

    def is_active(self) -> bool:
        return self.is_hovered or self.is_focused
