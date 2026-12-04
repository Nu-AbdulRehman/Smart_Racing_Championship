"""Base class every screen extends. The app calls these hooks; scenes never run their own loop.
update() runs once per frame in real time; step() runs at the fixed simulation rate."""

from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from srace.ui.app import App


class Scene:
    def __init__(self, app: "App") -> None:
        self.app = app

    def enter(self) -> None:
        """Called when the scene becomes the top of the stack."""

    def exit(self) -> None:
        """Called when the scene leaves the top of the stack."""

    def handle_event(self, event: pygame.event.Event) -> None:
        """One pygame event, after the app has handled quit and resize."""

    def update(self, dt: float) -> None:
        """Animations and input polling, once per frame with real seconds."""

    def step(self, dt: float) -> None:
        """Simulation at the fixed rate, already multiplied by the time scale."""

    def draw(self, surface: pygame.Surface) -> None:
        """Render the scene; must never change game state."""
