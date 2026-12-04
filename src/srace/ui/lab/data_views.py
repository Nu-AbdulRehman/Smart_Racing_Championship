"""Draws the non-graph Lab views: sorting bars, heap array and tree, DP heatmap, greedy list.
Neutral tones throughout; compared items are outlined and changes flash in the accent."""

import math
from dataclasses import dataclass
from typing import Any

import pygame

from srace.ui.lab.data_replay import ArrayState, ListState, TableState
from srace.ui.theme import Theme


def record_value(record: Any) -> float:
    if hasattr(record, "points"):
        return record.points

    return record


def record_label(record: Any) -> str:
    if hasattr(record, "racer_id"):
        return f"#{record.racer_id} {record.points}P"

    return str(record)


def draw_bars(surface: pygame.Surface, theme: Theme, rect: pygame.Rect, state: ArrayState) -> None:
    count = max(len(state.values), 1)
    slot = rect.width / count
    highest = max([record_value(value) for value in state.values] + [1])

    for index, value in enumerate(state.values):
        height = max(4, round((rect.height - 40) * record_value(value) / highest))
        bar = pygame.Rect(
            round(rect.left + index * slot + 4),
            rect.bottom - 24 - height,
            max(2, round(slot - 8)),
            height,
        )

        token = "accent" if index in state.changed else "text.muted"
        pygame.draw.rect(surface, theme[token], bar)
        if index in state.compared:
            pygame.draw.rect(surface, theme["text"], bar.inflate(6, 6), 2)

        if index == state.pivot:
            pygame.draw.line(
                surface,
                theme["text"],
                (bar.left, rect.bottom - 18),
                (bar.right, rect.bottom - 18),
                3,
            )

        label = theme.text(record_label(value), "display", 12, "text")
        surface.blit(label, label.get_rect(midtop=(bar.centerx, rect.bottom - 14)))


def tree_position(index: int, rect: pygame.Rect) -> tuple[int, int]:
    level = int(math.log2(index + 1))
    first_on_level = 2**level - 1
    slots = 2**level

    x = rect.left + (index - first_on_level + 0.5) * rect.width / slots
    y = rect.top + 40 + level * 70
    return round(x), y


def draw_heap(surface: pygame.Surface, theme: Theme, rect: pygame.Rect, state: ArrayState) -> None:
    array_top = rect.top
    cell = min(64, rect.width // max(len(state.values), 1))

    for index, value in enumerate(state.values):
        token = "accent.text" if index in state.changed else "text"
        label = theme.text(record_label(value), "display", 13, token)
        surface.blit(label, (rect.left + index * cell, array_top))

    tree_rect = pygame.Rect(rect.left, rect.top + 30, rect.width, rect.height - 120)
    for index in range(1, len(state.values)):
        pygame.draw.line(
            surface,
            theme["hud.rule"],
            tree_position((index - 1) // 2, tree_rect),
            tree_position(index, tree_rect),
            2,
        )

    for index, value in enumerate(state.values):
        center = tree_position(index, tree_rect)
        token = "accent" if index in state.changed else "text.muted"
        pygame.draw.circle(surface, theme[token], center, 18)
        if index in state.compared:
            pygame.draw.circle(surface, theme["text"], center, 22, 2)

        label = theme.text(record_label(value), "display", 12, "text")
        surface.blit(label, label.get_rect(midtop=(center[0], center[1] + 20)))

    draw_output(surface, theme, rect, state.output)


def draw_output(surface: pygame.Surface, theme: Theme, rect: pygame.Rect, output: list) -> None:
    words = []
    for record in output[-12:]:
        words.append(record_label(record))

    line = theme.text("OUT  " + "  ".join(words), "display", 15, "text")
    surface.blit(line, (rect.left, rect.bottom - 24))


def shade(theme: Theme, fraction: float, min_shade: float) -> pygame.Color:
    # Filled cells never fade fully into the ground, so a value of zero still shows.
    visible = min_shade + (1.0 - min_shade) * max(0.0, min(1.0, fraction))
    return theme["bg.base"].lerp(theme["text.muted"], visible)


@dataclass(slots=True)
class TableGrid:
    rect: pygame.Rect
    rows: int
    columns: int

    def cell(self, row: int, col: int) -> pygame.Rect:
        width = self.rect.width / max(self.columns, 1)
        height = min(40, self.rect.height / max(self.rows, 1))

        left = round(self.rect.left + col * width)
        top = round(self.rect.top + row * height)
        return pygame.Rect(left, top, math.ceil(width), math.ceil(height))


def draw_cell_value(surface: pygame.Surface, theme: Theme, cell: pygame.Rect, value: float) -> None:
    # Numbers only fit on small tables such as the knapsack; the refuel table stays a heatmap.
    if cell.width < 24 or cell.height < 16:
        return

    label = theme.text(f"{value:g}", "display", 13, "text")
    surface.blit(label, label.get_rect(center=cell.center))


def draw_table(
    surface: pygame.Surface, theme: Theme, grid: TableGrid, state: TableState, min_shade: float
) -> None:
    finite = [value for value in state.cells.values() if value != math.inf]
    highest = max(finite + [1])

    for (row, col), value in state.cells.items():
        if value != math.inf:
            cell = grid.cell(row, col)
            pygame.draw.rect(surface, shade(theme, value / highest, min_shade), cell)
            draw_cell_value(surface, theme, cell, value)

    for row, col in state.chosen:
        pygame.draw.rect(surface, theme["accent"], grid.cell(row, col), 2)

    if state.current is not None:
        pygame.draw.rect(surface, theme["text"], grid.cell(*state.current).inflate(4, 4), 2)

    caption = f"{grid.rows} ROWS x {grid.columns} COLUMNS"
    surface.blit(
        theme.text(caption, "display", 14, "text.muted"), (grid.rect.left, grid.rect.bottom + 8)
    )


def draw_greedy(
    surface: pygame.Surface, theme: Theme, rect: pygame.Rect, state: ListState, budget: int
) -> None:
    top = rect.top
    header = theme.text("ITEM   COST   BENEFIT   RATIO", "display", 15, "text.muted")
    surface.blit(header, (rect.left, top))

    spent = 0
    for item in state.order:
        top += 30
        is_taken = item.item_id in state.taken
        if is_taken:
            spent += item.cost
            pygame.draw.rect(surface, theme["accent"], (rect.left - 10, top + 2, 3, 20))

        ratio = item.benefit / item.cost if item.cost else math.inf
        text = f"#{item.item_id}   {item.cost}   {item.benefit}   {ratio:.2f}"
        token = "text" if item.item_id == state.current else "text.muted"
        surface.blit(theme.text(text, "display", 17, token), (rect.left, top))

    summary = f"SPENT {spent} / {budget}"
    surface.blit(theme.text(summary, "display_bold", 20, "text"), (rect.left, top + 44))
