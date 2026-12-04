"""Main loop: a stack of scenes, a fixed-step simulation accumulator and scene fades.
Rendering runs at the frame rate; simulation steps at a fixed rate times the time scale."""

import random
from collections.abc import Callable
from typing import Any

import pygame

from srace.fx.audio import SoundManager, load_sfx_config
from srace.ui.scenes.base import Scene
from srace.ui.scenes.placeholder import PlaceholderScene
from srace.ui.theme import Theme

SceneFactory = Callable[..., Scene]


class App:
    def __init__(self, ui_config: dict[str, Any], settings: dict[str, Any] | None = None) -> None:
        self.config = ui_config
        self.frame_rate = ui_config["frame_rate"]
        self.step_seconds = 1.0 / ui_config["simulation_rate"]
        self.max_steps_per_frame = ui_config["max_steps_per_frame"]

        # The mixer must start before pygame.init(), or it keeps the default settings.
        self.settings = settings or dict(ui_config["settings_defaults"])
        self.sound = SoundManager(load_sfx_config(), random.Random(self.settings["seed"]))
        self.apply_volumes()

        pygame.init()
        window = ui_config["window"]
        self.screen = pygame.display.set_mode((window["width"], window["height"]), pygame.RESIZABLE)
        pygame.display.set_caption(window["title"])

        self.theme = Theme(self.settings["theme"], ui_config)
        self.clock = pygame.time.Clock()

        self.scenes: list[Scene] = []
        self.screens: dict[str, SceneFactory] = {}

        self.time_scale = float(self.settings["time_scale"])
        self.accumulator = 0.0
        self.is_running = True

        self.fade_seconds = ui_config["scene_fade_seconds"]
        self.fade_left = 0.0

    @property
    def scene(self) -> Scene | None:
        if not self.scenes:
            return None

        return self.scenes[-1]

    def push(self, scene: Scene) -> None:
        if self.scene is not None:
            self.scene.exit()

        self.scenes.append(scene)
        self.start_transition()

    def pop(self) -> None:
        if not self.scenes:
            return

        self.scenes.pop().exit()
        if not self.scenes:
            self.is_running = False
            return

        self.sound.play("ui_back")
        self.start_transition()

    def replace(self, scene: Scene) -> None:
        if self.scenes:
            self.scenes.pop().exit()

        self.scenes.append(scene)
        self.start_transition()

    def start_transition(self) -> None:
        self.scene.enter()
        self.accumulator = 0.0
        self.fade_left = self.fade_seconds

    def quit(self) -> None:
        self.is_running = False

    def run(self, max_frames: int | None = None) -> None:
        """Loop until the stack is empty, quit is requested, or max_frames frames have run."""
        frames = 0

        while self.is_running and self.scene is not None:
            dt = self.clock.tick(self.frame_rate) / 1000.0
            self.frame(dt)

            frames += 1
            if max_frames is not None and frames >= max_frames:
                break

        pygame.quit()

    def frame(self, dt: float) -> None:
        self.dispatch_events()
        if self.scene is None:
            return

        self.scene.update(dt)
        self.sound.update(dt)
        self.run_steps(dt)

        self.scene.draw(self.screen)
        self.draw_fade(dt)
        pygame.display.flip()

    def dispatch_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
                return

            if self.scene is not None:
                self.scene.handle_event(event)

    def run_steps(self, dt: float) -> None:
        self.accumulator += dt * self.time_scale
        steps = 0

        # Cap the catch-up so a long stall never freezes the window.
        while self.accumulator >= self.step_seconds and steps < self.max_steps_per_frame:
            self.scene.step(self.step_seconds)
            self.accumulator -= self.step_seconds
            steps += 1

        if steps == self.max_steps_per_frame:
            self.accumulator = 0.0

    def draw_fade(self, dt: float) -> None:
        if self.fade_left <= 0:
            return

        alpha = round(255 * self.fade_left / self.fade_seconds)
        self.fade_left -= dt

        veil = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        veil.fill((*self.theme["bg.base"][:3], alpha))
        self.screen.blit(veil, (0, 0))

    def apply_volumes(self) -> None:
        for bus in ("master", "music", "sfx", "ui"):
            self.sound.set_volume(bus, self.settings[f"{bus}_volume"])

    def play_ui(self, sound_key: str) -> None:
        self.sound.play(sound_key)

    def switch_theme(self, name: str) -> None:
        self.theme.switch(name)
        self.settings["theme"] = name

    def register(self, name: str, factory: SceneFactory) -> None:
        """Each screen owner registers their scene under a name the menus open."""
        self.screens[name] = factory

    def open_screen(self, name: str, **options: Any) -> None:
        factory = self.screens.get(name)

        # Screens still being built open a stand-in page instead of crashing.
        if factory is None:
            self.push(PlaceholderScene(self, name, options))
            return

        self.push(factory(self, **options))
