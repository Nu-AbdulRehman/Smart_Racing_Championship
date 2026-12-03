"""Main Menu: the entry to every screen. Up/Down or the mouse to choose, Enter to open."""

import pygame

from srace.ui.layout import draw_hint, draw_title
from srace.ui.scenes.base import Scene
from srace.ui.scenes.instructions import InstructionsScene
from srace.ui.scenes.quick_race import QuickRaceScene
from srace.ui.scenes.settings_menu import SettingsScene
from srace.ui.widgets.button import Button
from srace.ui.widgets.focus_list import FocusList


class MainMenuScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        menu = app.config["menu"]

        entries = [
            ("Championship", self.open_championship),
            ("Quick Race", self.open_quick_race),
            ("Algorithm Lab", self.open_lab),
            ("Generate Track", self.open_generator),
            ("Instructions", self.open_instructions),
            ("Settings", self.open_settings),
            ("Quit", app.quit),
        ]

        buttons = []
        top = menu["top"] + menu["item_gap"] * 2
        for index, (text, action) in enumerate(entries):
            position = (menu["left"], top + index * menu["item_gap"])
            buttons.append(Button(app.theme, app.config["widgets"], position, text, action))

        self.focus = FocusList(buttons, app.play_ui)

    def enter(self) -> None:
        self.app.sound.play_music("menu")

    def open_championship(self) -> None:
        self.app.open_screen("championship", seed=self.app.settings["seed"])

    def open_quick_race(self) -> None:
        self.app.push(QuickRaceScene(self.app))

    def open_lab(self) -> None:
        self.app.open_screen("algorithm_lab")

    def open_generator(self) -> None:
        self.app.open_screen("generate_track", seed=self.app.settings["seed"])

    def open_instructions(self) -> None:
        self.app.push(InstructionsScene(self.app))

    def open_settings(self) -> None:
        self.app.push(SettingsScene(self.app))

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.quit()
            return

        self.focus.handle_event(event)

    def update(self, dt: float) -> None:
        self.focus.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        menu = self.app.config["menu"]
        surface.fill(theme["bg.base"])

        draw_title(surface, theme, menu, "Smart Racing", "Championship of algorithms")
        self.focus.draw(surface)
        draw_hint(surface, theme, menu, "Up/Down choose   Enter open   Esc quit")
