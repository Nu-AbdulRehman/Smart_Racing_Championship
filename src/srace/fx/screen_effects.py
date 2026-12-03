"""Screen-space effects: accent flash, LAP banner, chequered finish wipe and the event line.
Each draw function reads one timed effect record and never changes it."""

from typing import Any

import pygame

from srace.ui.theme import Theme


def draw_flash(surface: pygame.Surface, theme: Theme, screen: dict[str, Any], effect) -> None:
    color = theme["accent"]
    alpha = round(screen["flash_alpha"] * (1.0 - effect.progress))

    veil = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    veil.fill((color.r, color.g, color.b, alpha))
    surface.blit(veil, (0, 0))


def draw_banner(surface: pygame.Surface, theme: Theme, screen: dict[str, Any], effect) -> None:
    label = theme.text(effect.text, "display_bold", screen["banner_size"], "text").copy()

    # Fully visible for the first 60%, then fade out.
    fade = max(0.0, (effect.progress - 0.6) / 0.4)
    label.set_alpha(round(255 * (1.0 - fade)))

    surface.blit(label, label.get_rect(center=surface.get_rect().center))


def draw_wipe(surface: pygame.Surface, theme: Theme, screen: dict[str, Any], effect) -> None:
    square = screen["wipe_square"]
    width, height = surface.get_size()
    strip_width = square * 8

    left = round(effect.progress * (width + strip_width)) - strip_width
    top = height // 2 - square

    for column in range(8):
        for row in range(2):
            token = "text" if (column + row) % 2 == 0 else "bg.base"
            rect = (left + column * square, top + row * square, square, square)
            pygame.draw.rect(surface, theme[token], rect)


def draw_event_line(surface: pygame.Surface, theme: Theme, screen: dict[str, Any], effect) -> None:
    label = theme.text(effect.text, "display", screen["event_line_size"], "text").copy()

    # Slides down into place over the first 0.15 s, fades in the last moments.
    slide = screen["event_line_slide"] * max(0.0, 1.0 - effect.elapsed / 0.15)
    time_left = effect.duration - effect.elapsed
    alpha = round(255 * min(1.0, time_left / screen["event_line_fade"]))

    label.set_alpha(alpha)
    rect = label.get_rect(midtop=(surface.get_width() // 2, screen["event_line_top"] - slide))
    surface.blit(label, rect)

    underline = pygame.Surface((rect.width, 2), pygame.SRCALPHA)
    underline.fill((*theme["accent"][:3], alpha))
    surface.blit(underline, rect.bottomleft)


SCREEN_DRAWERS = {
    "flash": draw_flash,
    "lap_banner": draw_banner,
    "finish_wipe": draw_wipe,
    "event_line": draw_event_line,
}


def draw_screen_effect(
    surface: pygame.Surface, theme: Theme, screen: dict[str, Any], effect
) -> None:
    drawer = SCREEN_DRAWERS.get(effect.name)

    if drawer is not None:
        drawer(surface, theme, screen, effect)
