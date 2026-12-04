"""Racing HUD: typography in the corners with thin rules, no boxes.
Top left position and lap, top right clock, right side top 4, bottom fuel, nitro and next gate."""

from dataclasses import dataclass
from typing import Any

import pygame

from srace.ui.theme import Theme


@dataclass(slots=True, frozen=True)
class StandingRow:
    position: int
    name: str
    is_player: bool
    note: str = ""


@dataclass(slots=True, frozen=True)
class HudState:
    position: int
    racer_count: int
    lap: int
    laps: int
    preset: str
    race_time: float
    best_lap: float | None
    fuel: int
    max_fuel: int
    is_fuel_low: bool
    nitro_charges: int
    max_charges: int
    nitro_left: float
    next_label: str
    next_distance: float
    missed: int | None
    standings: tuple[StandingRow, ...]
    hint: str


def format_time(seconds: float | None) -> str:
    """m:ss.cc, or a dash when there is no time yet."""
    if seconds is None:
        return "-:--.--"

    minutes = int(seconds // 60)
    return f"{minutes}:{seconds - minutes * 60:05.2f}"


class Hud:
    def __init__(self, theme: Theme, layout: dict[str, Any]) -> None:
        self.theme = theme
        self.layout = layout

    def text(self, text: str, role: str, size: int, token: str = "text") -> pygame.Surface:
        return self.theme.text(text, role, size, token)

    def draw(self, surface: pygame.Surface, state: HudState, clock: float) -> None:
        self.draw_position(surface, state)
        self.draw_clock(surface, state)
        self.draw_standings(surface, state)

        self.draw_fuel(surface, state, clock)
        self.draw_next(surface, state)

    def draw_position(self, surface: pygame.Surface, state: HudState) -> None:
        margin = self.layout["margin"]
        big = self.text(f"P{state.position}", "display_bold", self.layout["position_size"])
        count_size = self.layout["count_size"]
        count = self.text(f"/{state.racer_count}", "display", count_size, "text.muted")

        surface.blit(big, (margin, margin))
        baseline = (margin + big.get_width() + 4, margin + big.get_height() - 10)
        surface.blit(count, count.get_rect(bottomleft=baseline))

        lap = f"LAP {state.lap}/{state.laps}   {state.preset.upper()}"
        line = self.text(lap, "display", self.layout["value_size"], "text.muted")
        surface.blit(line, (margin, margin + big.get_height()))

    def draw_clock(self, surface: pygame.Surface, state: HudState) -> None:
        right = surface.get_width() - self.layout["margin"]
        top = self.layout["margin"]

        clock = self.text(format_time(state.race_time), "display_bold", self.layout["clock_size"])
        surface.blit(clock, clock.get_rect(topright=(right, top)))

        best = f"BEST {format_time(state.best_lap)}"
        label = self.text(best, "display", self.layout["label_size"], "text.muted")
        surface.blit(label, label.get_rect(topright=(right, top + clock.get_height())))

    def draw_standings(self, surface: pygame.Surface, state: HudState) -> None:
        """Live order with thin dividers; the player's row has an accent bar on its left."""
        width = self.layout["standings_width"]
        left = surface.get_width() - self.layout["margin"] - width
        top = self.layout["standings_top"]
        height = self.layout["row_height"]

        for row in state.standings:
            self.draw_standing_row(surface, row, left, top)
            pygame.draw.line(surface, self.theme["hud.rule"], (left, top + height - 4),
                             (left + width, top + height - 4), 1)  # fmt: skip
            top += height

    def draw_standing_row(self, surface: pygame.Surface, row: StandingRow, left: int, top: int):
        size = self.layout["value_size"] - 4
        token = "text" if row.is_player else "text.muted"

        if row.is_player:
            pygame.draw.rect(surface, self.theme["accent"], (left - 10, top + 2, 3, size))

        surface.blit(self.text(str(row.position), "display_bold", size, token), (left, top))
        surface.blit(self.text(row.name.upper(), "display", size, token), (left + 32, top))

        if row.note:
            note = self.text(row.note, "display", size, "text.muted")
            right = left + self.layout["standings_width"]
            surface.blit(note, note.get_rect(topright=(right, top)))

    def draw_fuel(self, surface: pygame.Surface, state: HudState, clock: float) -> None:
        """Fuel number and bar (accent when low, the number blinking), then nitro pips."""
        margin = self.layout["margin"]
        bottom = surface.get_height() - margin
        token = "accent" if state.is_fuel_low else "text"

        is_blink_off = state.is_fuel_low and int(clock * self.layout["blink_hz"] * 2) % 2 == 1
        if not is_blink_off:
            number = self.text(str(state.fuel), "display_bold", self.layout["fuel_size"], token)
            surface.blit(number, number.get_rect(bottomleft=(margin, bottom - 30)))

        self.draw_fuel_bar(surface, state, margin, bottom - 24, token)
        self.draw_pips(surface, state, margin, bottom - 6)

    def draw_fuel_bar(self, surface, state: HudState, left: int, top: int, token: str) -> None:
        width = self.layout["fuel_bar_width"]
        height = self.layout["fuel_bar_height"]
        filled = round(width * max(0, state.fuel) / state.max_fuel)

        pygame.draw.rect(surface, self.theme["hud.rule"], (left, top, width, height))
        pygame.draw.rect(surface, self.theme[token], (left, top, filled, height))

    def draw_pips(self, surface, state: HudState, left: int, center_y: int) -> None:
        """One diamond per possible charge; filled ones are held, plus a countdown while on."""
        size = self.layout["pip_size"]

        for index in range(state.max_charges):
            x = left + size + index * self.layout["pip_gap"]
            diamond = [(x, center_y - size), (x + size, center_y),
                       (x, center_y + size), (x - size, center_y)]  # fmt: skip
            is_held = index < state.nitro_charges
            pygame.draw.polygon(surface, self.theme["text" if is_held else "hud.rule"], diamond)

        if state.nitro_left > 0:
            size = self.layout["label_size"] + 3
            label = self.text(f"NITRO {state.nitro_left:.1f}", "display_bold", size, "accent")
            after = left + state.max_charges * self.layout["pip_gap"] + 10
            surface.blit(label, label.get_rect(midleft=(after, center_y)))

    def draw_next(self, surface: pygame.Surface, state: HudState) -> None:
        right = surface.get_width() - self.layout["margin"]
        bottom = surface.get_height() - self.layout["margin"]
        hint = self.text(state.hint.upper(), "body", self.layout["hint_size"], "text.muted")
        surface.blit(hint, hint.get_rect(bottomright=(right, bottom)))

        if state.missed is not None:
            text, token = f"CP {state.missed} MISSED · RETURN", "accent"
        else:
            text, token = f"NEXT {state.next_label}  {state.next_distance:.0f} M", "text"

        line = self.text(text, "display_bold", self.layout["value_size"], token)
        surface.blit(line, line.get_rect(bottomright=(right, bottom - hint.get_height() - 6)))
