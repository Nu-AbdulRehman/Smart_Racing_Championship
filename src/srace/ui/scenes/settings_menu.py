"""Settings: volumes, theme, effects quality, reduced motion, time scale and seed.
Every change applies at once and is saved to settings.json when leaving the screen."""

from collections.abc import Callable
from typing import Any

import pygame

from srace.ui.layout import draw_hint, draw_title
from srace.ui.scenes.base import Scene
from srace.ui.settings import save_settings, settings_path
from srace.ui.theme import THEME_NAMES
from srace.ui.widgets.base import Widget
from srace.ui.widgets.button import Button
from srace.ui.widgets.focus_list import FocusList
from srace.ui.widgets.selector import Selector
from srace.ui.widgets.slider import Slider

VOLUME_KEYS = ("master_volume", "music_volume", "sfx_volume", "ui_volume")
THEME_LABELS = {"dark": "Night", "light": "Paper"}


def option_name(value: Any) -> str:
    """On/off settings are stored as booleans but shown as words."""
    if value is True:
        return "on"

    if value is False:
        return "off"

    return value


def option_value(name: str) -> Any:
    if name == "on":
        return True

    if name == "off":
        return False

    return name


class SettingsScene(Scene):
    def __init__(self, app, path=None) -> None:
        super().__init__(app)
        self.path = path or settings_path(app.config)
        self.row = 0

        widgets = []
        for key in VOLUME_KEYS:
            label = key.replace("_", " ")
            widgets.append(self.slider(label, (0.0, 1.0, 0.1), key))

        widgets.append(self.theme_selector())
        widgets.append(self.choice("vfx quality", app.config["vfx_qualities"], "vfx_quality"))
        widgets.append(self.choice("reduced motion", ["off", "on"], "reduced_motion"))
        widgets.append(self.time_scale_selector())

        low, high = app.config["seed_range"]
        widgets.append(self.slider("seed", (low, high, 1), "seed"))
        widgets.append(self.button("Back", self.leave))

        self.focus = FocusList(widgets, app.play_ui)

    def next_position(self) -> tuple[int, int]:
        menu = self.app.config["menu"]
        top = menu["top"] + menu["item_gap"] + self.row * menu["row_gap"]
        self.row += 1

        return menu["left"], top

    def setter(self, key: str, convert: Callable[[Any], Any]) -> Callable[[Any], None]:
        def apply(value: Any) -> None:
            self.app.settings[key] = convert(value)
            self.app.apply_volumes()

        return apply

    def slider(self, label: str, value_range: tuple, key: str) -> Widget:
        value = self.app.settings[key]
        convert = int if isinstance(value, int) else float
        widgets = self.app.config["widgets"]

        return Slider(
            self.app.theme,
            widgets,
            self.next_position(),
            label,
            value_range,
            value,
            self.setter(key, convert),
        )

    def choice(self, label: str, options: list[str], key: str) -> Widget:
        value = self.app.settings[key]
        index = options.index(option_name(value))

        def apply(chosen: int) -> None:
            self.app.settings[key] = option_value(options[chosen])

        return Selector(
            self.app.theme,
            self.app.config["widgets"],
            self.next_position(),
            label,
            options,
            index,
            apply,
        )

    def theme_selector(self) -> Widget:
        labels = [THEME_LABELS[name] for name in THEME_NAMES]
        index = THEME_NAMES.index(self.app.settings["theme"])

        def apply(chosen: int) -> None:
            self.app.switch_theme(THEME_NAMES[chosen])

        return Selector(
            self.app.theme,
            self.app.config["widgets"],
            self.next_position(),
            "theme",
            labels,
            index,
            apply,
        )

    def time_scale_selector(self) -> Widget:
        scales = []
        for scale in self.app.config["time_scales"]:
            if scale > 0:
                scales.append(scale)

        labels = [f"{scale}x" for scale in scales]
        index = scales.index(self.app.settings["time_scale"])

        def apply(chosen: int) -> None:
            self.app.settings["time_scale"] = scales[chosen]
            self.app.time_scale = float(scales[chosen])

        return Selector(
            self.app.theme,
            self.app.config["widgets"],
            self.next_position(),
            "time scale",
            labels,
            index,
            apply,
        )

    def button(self, text: str, action: Callable[[], None]) -> Widget:
        left, top = self.next_position()
        return Button(self.app.theme, self.app.config["widgets"], (left, top + 12), text, action)

    def leave(self) -> None:
        save_settings(self.app.settings, self.path)
        self.app.pop()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.leave()
            return

        self.focus.handle_event(event)

    def update(self, dt: float) -> None:
        self.focus.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        menu = self.app.config["menu"]
        surface.fill(theme["bg.base"])

        draw_title(surface, theme, menu, "Settings", "Saved when you leave this screen")
        self.focus.draw(surface)
        draw_hint(surface, theme, menu, "Up/Down choose   Left/Right change   Esc save and back")
