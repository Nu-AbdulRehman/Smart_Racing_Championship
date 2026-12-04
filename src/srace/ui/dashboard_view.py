"""Drawing helpers for the Championship Dashboard: result rows, standings rows and the podium.
Rows are plain strings so the shared Table widget can draw them."""

import time
from dataclasses import dataclass
from typing import Any

import pygame

from srace.core.instrumentation import Counters
from srace.core.models import ChampionshipEntry, RaceResult
from srace.engine.championship import Championship
from srace.ui.theme import Theme

SORT_NAMES = {"merge": "Merge Sort", "quick": "Quick Sort", "heap": "Heap Sort"}


@dataclass(slots=True)
class SortReport:
    method: str
    standings: list[ChampionshipEntry]
    comparisons: int
    milliseconds: float
    is_agreed: bool


def measure_standings(championship: Championship, method: str) -> SortReport:
    """Ranks once with counters for the comparison count, once more for the time."""
    counters = Counters()
    standings = championship.standings(method, counters)

    start = time.perf_counter_ns()
    championship.standings(method)
    elapsed = (time.perf_counter_ns() - start) / 1_000_000

    agreed = championship.rankings_agree()
    return SortReport(method, standings, counters.get("compare"), elapsed, agreed)


def lap_text(seconds: float | None) -> str:
    if seconds is None:
        return "-"

    minutes = int(seconds // 60)
    return f"{minutes}:{seconds - minutes * 60:06.3f}"


def result_rows(results: list[RaceResult], names: dict[int, str]) -> list[list[str]]:
    rows = []
    for result in results:
        finish = "DNF" if result.is_dnf else lap_text(result.finish_time)
        rows.append([str(result.position), names[result.racer_id], finish, str(result.points)])

    return rows


def standing_rows(standings: list[ChampionshipEntry]) -> list[list[str]]:
    rows = []
    for place, entry in enumerate(standings, start=1):
        rows.append(
            [
                str(place),
                entry.name,
                str(entry.points),
                str(entry.wins),
                str(entry.position_sum),
                lap_text(entry.fastest_lap),
            ]
        )

    return rows


def draw_podium(
    surface: pygame.Surface, theme: Theme, config: dict[str, Any], top_three: list, rise: float
) -> None:
    """Second, first, third from left to right; the winner's block is the accent colour.
    rise grows from 0 to 1 while the blocks come up."""
    order = [1, 0, 2]
    width = config["podium_width"]
    floor = config["podium_floor"]

    for slot, place in enumerate(order):
        if place >= len(top_three):
            continue

        height = max(1, round(config["podium_heights"][place] * rise))
        left = config["podium_left"] + slot * (width + 8)
        block = pygame.Rect(left, floor - height, width, height)

        token = "accent" if place == 0 else "text.muted"
        pygame.draw.rect(surface, theme[token], block)
        draw_podium_labels(surface, theme, config, block, place, top_three[place].name)


def draw_podium_labels(
    surface: pygame.Surface,
    theme: Theme,
    config: dict[str, Any],
    block: pygame.Rect,
    place: int,
    name: str,
) -> None:
    number = theme.text(str(place + 1), "display_bold", 40, "bg.base")
    surface.blit(number, number.get_rect(midtop=(block.centerx, block.top + 8)))

    label = theme.text(name.upper(), "display_bold", config["name_size"], "text")
    surface.blit(label, label.get_rect(midbottom=(block.centerx, block.top - 8)))
