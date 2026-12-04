"""Shared screen furniture: the big condensed title, its subtitle and the bottom key hint."""

from typing import Any

import pygame

from srace.ui.theme import Theme


def draw_title(
    surface: pygame.Surface, theme: Theme, menu: dict[str, Any], title: str, subtitle: str
) -> None:
    left = menu["left"]
    title_surface = theme.text(title.upper(), "display_bold", menu["title_size"], "text")
    surface.blit(title_surface, (left, menu["top"] - menu["title_size"]))

    subtitle_surface = theme.text(subtitle.upper(), "display", menu["subtitle_size"], "text.muted")
    surface.blit(subtitle_surface, (left, menu["top"] + 4))


def draw_hint(surface: pygame.Surface, theme: Theme, menu: dict[str, Any], hint: str) -> None:
    hint_surface = theme.text(hint.upper(), "body", menu["hint_size"], "text.muted")
    corner = surface.get_rect().inflate(-2 * menu["left"], -48).bottomleft

    surface.blit(hint_surface, hint_surface.get_rect(bottomleft=corner))
