"""Instructions: the goal of a race and every control, in two plain columns."""

import pygame

from srace.ui.layout import draw_hint, draw_title
from srace.ui.scenes.base import Scene

GOAL_LINES = [
    "Drive every lap through the checkpoints in order.",
    "Roads close, oil spills and stations switch off during the race.",
    "Plan routes and fuel stops; the fastest finish wins the most points.",
]

CONTROLS = [
    ("Autopilot", "Follows the planned route for the chosen preset"),
    ("1 - 4 or click", "Pick an exit at an intersection"),
    ("Space", "Use a nitro charge"),
    ("R", "Accept a refuel; arrows change the amount"),
    ("P", "Cycle route presets"),
    ("Tab", "Open the route planner"),
    ("Esc", "Pause or go back"),
]


class InstructionsScene(Scene):
    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN):
            self.app.pop()

        if event.type == pygame.MOUSEBUTTONDOWN:
            self.app.pop()

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        menu = self.app.config["menu"]
        surface.fill(theme["bg.base"])
        draw_title(surface, theme, menu, "Instructions", "How a race works")

        top = menu["top"] + menu["item_gap"]
        for line in GOAL_LINES:
            surface.blit(theme.text(line, "body", menu["body_size"], "text"), (menu["left"], top))
            top += menu["line_gap"]

        top += menu["line_gap"]
        for key, meaning in CONTROLS:
            surface.blit(
                theme.text(key.upper(), "display_bold", menu["body_size"] + 2, "text"),
                (menu["left"], top),
            )
            surface.blit(
                theme.text(meaning, "body", menu["body_size"], "text.muted"),
                (menu["left"] + 180, top),
            )
            top += menu["line_gap"]

        draw_hint(surface, theme, menu, "Esc or click to go back")
