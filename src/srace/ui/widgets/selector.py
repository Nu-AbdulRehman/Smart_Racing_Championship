"""Choice widget that cycles through options with a click or the arrow keys.
Stands in for a dropdown: no floating boxes, just the label and the chosen value."""

from collections.abc import Callable
from typing import Any

import pygame

from srace.ui.theme import Theme
from srace.ui.widgets.base import Widget


class Selector(Widget):
    def __init__(
        self,
        theme: Theme,
        config: dict[str, Any],
        position: tuple[int, int],
        label: str,
        options: list[str],
        index: int,
        on_change: Callable[[int], None],
    ) -> None:
        super().__init__(theme, config, position)
        self.label = label
        self.options = options
        self.index = index
        self.on_change = on_change

        self.rect.size = (config["slider_width"], config["row_height"])

    @property
    def value(self) -> str:
        return self.options[self.index]

    def move(self, offset: int) -> None:
        self.index = (self.index + offset) % len(self.options)
        self.on_change(self.index)

    def handle_event(self, event: pygame.event.Event) -> bool:
        super().handle_event(event)

        if event.type == pygame.MOUSEBUTTONDOWN and self.rect.collidepoint(event.pos):
            offset = -1 if event.button == 3 else 1
            self.move(offset)
            return True

        if event.type == pygame.KEYDOWN and self.is_focused:
            if event.key in (pygame.K_RIGHT, pygame.K_RETURN, pygame.K_SPACE):
                self.move(1)
                return True

            if event.key == pygame.K_LEFT:
                self.move(-1)
                return True

        return False

    def draw(self, surface: pygame.Surface) -> None:
        size = self.config["label_size"]
        label_token = "text" if self.is_active() else "text.muted"
        surface.blit(self.theme.text(self.label.upper(), "display", size, label_token), self.rect)

        value = self.theme.text(f"< {self.value.upper()} >", "display_bold", size, "text")
        surface.blit(value, value.get_rect(topright=self.rect.topright))
