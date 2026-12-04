"""Keyboard and mouse focus over a column of widgets: Up/Down or Tab move, hover focuses.
Every menu screen uses it, so all of them work without a mouse."""

from collections.abc import Callable

import pygame

from srace.ui.widgets.base import Widget

NEXT_KEYS = (pygame.K_DOWN, pygame.K_TAB)
PREVIOUS_KEYS = (pygame.K_UP,)


class FocusList:
    def __init__(self, widgets: list[Widget], play: Callable[[str], None] | None = None) -> None:
        self.widgets = widgets
        self.play = play
        self.index = 0
        self.apply_focus()

    def sound(self, sound_key: str) -> None:
        if self.play is not None:
            self.play(sound_key)

    def apply_focus(self) -> None:
        for position, widget in enumerate(self.widgets):
            widget.is_focused = position == self.index

    def move(self, offset: int) -> None:
        self.index = (self.index + offset) % len(self.widgets)
        self.apply_focus()
        self.sound("ui_hover")

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.KEYDOWN and event.key in NEXT_KEYS:
            self.move(1)
            return True

        if event.type == pygame.KEYDOWN and event.key in PREVIOUS_KEYS:
            self.move(-1)
            return True

        for position, widget in enumerate(self.widgets):
            is_motion = event.type == pygame.MOUSEMOTION
            if is_motion and position != self.index and widget.rect.collidepoint(event.pos):
                self.index = position
                self.apply_focus()
                self.sound("ui_hover")

            if widget.handle_event(event):
                self.sound("ui_click")
                return True

        return False

    def update(self, dt: float) -> None:
        for widget in self.widgets:
            widget.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        for widget in self.widgets:
            widget.draw(surface)
