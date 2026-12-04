"""Stand-in page for a screen that is not registered yet; shows the options it was opened with."""

from typing import Any

import pygame

from srace.ui.layout import draw_hint, draw_title
from srace.ui.scenes.base import Scene


class PlaceholderScene(Scene):
    def __init__(self, app, name: str, options: dict[str, Any]) -> None:
        super().__init__(app)
        self.name = name
        self.options = options

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.app.pop()

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            self.app.pop()

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        menu = self.app.config["menu"]
        surface.fill(theme["bg.base"])

        title = self.name.replace("_", " ")
        draw_title(surface, theme, menu, title, "This screen is not available in this build yet")

        top = menu["top"] + menu["item_gap"] * 2
        for key, value in self.options.items():
            line = theme.text(f"{key.upper()}  {value}", "display", menu["body_size"], "text")
            surface.blit(line, (menu["left"], top))
            top += menu["line_gap"]

        draw_hint(surface, theme, menu, "Esc back")
