"""Quick Race setup: pick a circuit, laps and route preset, then start the race screen."""

import pygame

from srace.ui.layout import draw_hint, draw_title
from srace.ui.menu_data import available_circuits, lap_choices, preset_names
from srace.ui.scenes.base import Scene
from srace.ui.widgets.button import Button
from srace.ui.widgets.focus_list import FocusList
from srace.ui.widgets.selector import Selector


class QuickRaceScene(Scene):
    def __init__(self, app) -> None:
        super().__init__(app)
        self.choices = {
            "circuit": available_circuits(),
            "laps": lap_choices(),
            "preset": preset_names(),
        }
        self.chosen = {"circuit": 0, "laps": len(self.choices["laps"]) - 1, "preset": 0}

        widgets = []
        for row, name in enumerate(self.choices):
            if self.choices[name]:
                widgets.append(self.make_selector(row, name))

        start_top = self.row_top(len(self.choices)) + app.config["menu"]["item_gap"]
        position = (app.config["menu"]["left"], start_top)
        widgets.append(Button(app.theme, app.config["widgets"], position, "Start", self.start))
        explore_position = (position[0], start_top + 46)
        widgets.append(
            Button(app.theme, app.config["widgets"], explore_position, "Explore", self.explore)
        )
        widgets.append(
            Button(app.theme, app.config["widgets"], (position[0], start_top + 92), "Back", app.pop)
        )

        self.focus = FocusList(widgets, app.play_ui)

    def row_top(self, row: int) -> int:
        menu = self.app.config["menu"]
        return menu["top"] + menu["item_gap"] * 2 + row * menu["item_gap"]

    def make_selector(self, row: int, name: str) -> Selector:
        position = (self.app.config["menu"]["left"], self.row_top(row))

        def remember(index: int) -> None:
            self.chosen[name] = index

        options = self.choices[name]
        return Selector(
            self.app.theme,
            self.app.config["widgets"],
            position,
            name,
            options,
            self.chosen[name],
            remember,
        )

    def is_ready(self) -> bool:
        for options in self.choices.values():
            if not options:
                return False

        return True

    def open_with_choices(self, screen: str) -> None:
        if not self.is_ready():
            return

        circuit = self.choices["circuit"][self.chosen["circuit"]]
        laps = int(self.choices["laps"][self.chosen["laps"]])
        preset = self.choices["preset"][self.chosen["preset"]]

        seed = self.app.settings["seed"]
        self.app.open_screen(screen, circuit=circuit, laps=laps, preset=preset, seed=seed)

    def start(self) -> None:
        self.open_with_choices("racing")

    def explore(self) -> None:
        """The Track Explorer for the chosen circuit; Enter there starts the same race."""
        self.open_with_choices("track_explorer")

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.pop()
            return

        self.focus.handle_event(event)

    def update(self, dt: float) -> None:
        self.focus.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        menu = self.app.config["menu"]
        surface.fill(theme["bg.base"])

        subtitle = "One race, no championship points"
        if not self.is_ready():
            subtitle = "Circuits, laps or presets are missing from this build"

        draw_title(surface, theme, menu, "Quick Race", subtitle)
        self.focus.draw(surface)
        draw_hint(surface, theme, menu, "Left/Right change   Enter choose   Esc back")
