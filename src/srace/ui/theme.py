"""Night and Paper themes: colour tokens from config/themes/*.json, fonts and a text cache.
Renderers ask for colours by token name only, never by literal value."""

import json
from collections import OrderedDict
from pathlib import Path
from typing import Any

import pygame

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CONFIG_DIR = PROJECT_ROOT / "config"
THEME_NAMES = ("dark", "light")


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_ui_config() -> dict[str, Any]:
    return load_json(CONFIG_DIR / "ui.json")


def parse_color(text: str | None) -> pygame.Color | None:
    """'#RRGGBB' or '#RRGGBBAA' to a Color; None means the token is not drawn in this theme."""
    if text is None:
        return None

    return pygame.Color(text)


def load_theme_colors(name: str) -> dict[str, pygame.Color | None]:
    raw = load_json(CONFIG_DIR / "themes" / f"{name}.json")

    colors = {}
    for token, value in raw["colors"].items():
        colors[token] = parse_color(value)

    return colors


class Theme:
    """Holds the active theme's colours plus cached fonts and rendered text."""

    def __init__(self, name: str, ui_config: dict[str, Any]) -> None:
        self.font_paths = ui_config["fonts"]
        self.text_cache_size = ui_config["text_cache_size"]

        self.fonts: dict[tuple[str, int], pygame.font.Font] = {}
        self.text_cache: OrderedDict[tuple, pygame.Surface] = OrderedDict()
        self.version = 0

        self.name = name
        self.colors = load_theme_colors(name)

    def switch(self, name: str) -> None:
        self.name = name
        self.colors = load_theme_colors(name)

        # Cached surfaces elsewhere compare this number to know when to rebuild.
        self.text_cache.clear()
        self.version += 1

    def toggled_name(self) -> str:
        if self.name == "dark":
            return "light"

        return "dark"

    def __getitem__(self, token: str) -> pygame.Color | None:
        return self.colors[token]

    def is_drawn(self, token: str) -> bool:
        return self.colors[token] is not None

    def font(self, role: str, size: int) -> pygame.font.Font:
        cache_key = (role, size)
        if cache_key in self.fonts:
            return self.fonts[cache_key]

        path = PROJECT_ROOT / self.font_paths[role]
        font = pygame.font.Font(path if path.exists() else None, size)

        self.fonts[cache_key] = font
        return font

    def text(self, text: str, role: str, size: int, token: str = "text") -> pygame.Surface:
        """Rendered text in a token colour; repeated labels come from the cache."""
        cache_key = (text, role, size, token)
        if cache_key in self.text_cache:
            self.text_cache.move_to_end(cache_key)
            return self.text_cache[cache_key]

        surface = self.font(role, size).render(text, True, self.colors[token])
        self.text_cache[cache_key] = surface

        if len(self.text_cache) > self.text_cache_size:
            self.text_cache.popitem(last=False)

        return surface
