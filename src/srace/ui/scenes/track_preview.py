"""Track viewer: pan with drag or WASD/arrows, zoom with the wheel or +/-, T switches theme.
Used to preview any circuit file and as the base check that tracks render smoothly."""

import random

import pygame

from srace.core.track_io import Track
from srace.ui.camera import Camera
from srace.ui.scenes.base import Scene
from srace.ui.track_renderer import TrackRenderer

PAN_KEYS = {
    pygame.K_LEFT: (1, 0),
    pygame.K_a: (1, 0),
    pygame.K_RIGHT: (-1, 0),
    pygame.K_d: (-1, 0),
    pygame.K_UP: (0, 1),
    pygame.K_w: (0, 1),
    pygame.K_DOWN: (0, -1),
    pygame.K_s: (0, -1),
}


class TrackPreviewScene(Scene):
    def __init__(self, app, track: Track) -> None:
        super().__init__(app)
        self.track = track
        self.renderer = TrackRenderer(track, app.theme, app.config["track"])

        self.camera = Camera(app.config["camera"], app.screen.get_size())
        self.camera.fit(*self.renderer.bounds)
        self.pan_speed = app.config["camera"]["pan_speed"]

        self.rng = random.Random(track.seed)
        self.is_dragging = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.VIDEORESIZE:
            self.camera.resize(event.size)

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.is_dragging = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.is_dragging = False

        elif event.type == pygame.MOUSEMOTION and self.is_dragging:
            self.camera.pan_screen(*event.rel)
        elif event.type == pygame.MOUSEWHEEL:
            self.zoom_with_wheel(event.y)

        elif event.type == pygame.KEYDOWN:
            self.handle_key(event.key)

    def zoom_with_wheel(self, direction: int) -> None:
        anchor = pygame.mouse.get_pos()

        if direction > 0:
            self.camera.zoom_in(anchor)
        elif direction < 0:
            self.camera.zoom_out(anchor)

    def handle_key(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            self.app.pop()
        elif key == pygame.K_t:
            self.app.switch_theme(self.app.theme.toggled_name())

        elif key in (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS):
            self.camera.zoom_in()
        elif key in (pygame.K_MINUS, pygame.K_KP_MINUS):
            self.camera.zoom_out()

    def update(self, dt: float) -> None:
        pressed = pygame.key.get_pressed()

        for key, (dx, dy) in PAN_KEYS.items():
            if pressed[key]:
                self.camera.pan_screen(dx * self.pan_speed * dt, dy * self.pan_speed * dt)

        self.camera.update(dt, self.rng)

    def draw(self, surface: pygame.Surface) -> None:
        self.renderer.draw(surface, self.camera)
        theme = self.app.theme

        name = theme.text(self.track.name.upper(), "display_bold", 32, "text")
        surface.blit(name, (24, 18))

        fps = f"{self.app.clock.get_fps():.0f} FPS   ZOOM {self.camera.zoom:g}x"
        surface.blit(theme.text(fps, "display", 16, "text.muted"), (24, 58))

        hint = "DRAG / WASD PAN   WHEEL ZOOM   T THEME   ESC BACK"
        hint_surface = theme.text(hint, "body", 13, "text.muted")
        surface.blit(
            hint_surface,
            hint_surface.get_rect(bottomright=surface.get_rect().inflate(-48, -36).bottomright),
        )
