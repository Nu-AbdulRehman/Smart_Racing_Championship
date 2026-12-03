"""Keyboard and mouse focus over a column of widgets: Up/Down or Tab move, hover focuses.
Every menu screen uses it, so all of them work without a mouse."""

import pygame

from srace.ui.widgets.base import Widget

NEXT_KEYS = (pygame.K_DOWN, pygame.K_TAB)
PREVIOUS_KEYS = (pygame.K_UP,)


class FocusList:
    def __init__(self, widgets: list[Widget]) -> None:
        self.widgets = widgets
        self.index = 0
        self.apply_focus()

    def apply_focus(self) -> None:
        for position, widget in enumerate(self.widgets):
            widget.is_focused = position == self.index

    def move(self, offset: int) -> None:
        self.index = (self.index + offset) % len(self.widgets)
        self.apply_focus()

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key in NEXT_KEYS:
            self.move(1)
            return True

        if event.type == pygame.KEYDOWN and event.key in PREVIOUS_KEYS:
            self.move(-1)
            return True

        for position, widget in enumerate(self.widgets):
            if event.type == pygame.MOUSEMOTION and widget.rect.collidepoint(event.pos):
                self.index = position
                self.apply_focus()

            if widget.handle_event(event):
                return True

        return False

    def update(self, dt: float) -> None:
        for widget in self.widgets:
            widget.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        for widget in self.widgets:
            widget.draw(surface)
