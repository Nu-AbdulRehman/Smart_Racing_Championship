"""Plain text table with thin rules between rows and an optional accent bar on one row."""

from typing import Any

import pygame

from srace.ui.theme import Theme
from srace.ui.widgets.base import Widget


class Table(Widget):
    def __init__(
        self,
        theme: Theme,
        config: dict[str, Any],
        position: tuple[int, int],
        columns: list[tuple[str, int]],
    ) -> None:
        """columns are (heading, width in pixels)."""
        super().__init__(theme, config, position)
        self.columns = columns
        self.rows: list[list[str]] = []
        self.highlight_row: int | None = None

        self.resize_rect()

    def set_rows(self, rows: list[list[str]], highlight_row: int | None = None) -> None:
        self.rows = rows
        self.highlight_row = highlight_row
        self.resize_rect()

    def resize_rect(self) -> None:
        width = 0
        for _, column_width in self.columns:
            width += column_width

        self.rect.size = (width, self.config["row_height"] * (len(self.rows) + 1))

    def draw_cells(self, surface: pygame.Surface, cells: list[str], top: int, token: str) -> None:
        x = self.rect.left
        size = self.config["label_size"]

        for (_, column_width), cell in zip(self.columns, cells, strict=False):
            surface.blit(self.theme.text(cell, "display", size, token), (x + 8, top + 6))
            x += column_width

    def draw(self, surface: pygame.Surface) -> None:
        row_height = self.config["row_height"]
        headings = []
        for heading, _ in self.columns:
            headings.append(heading.upper())

        self.draw_cells(surface, headings, self.rect.top, "text.muted")

        for index, row in enumerate(self.rows):
            top = self.rect.top + row_height * (index + 1)
            pygame.draw.line(
                surface, self.theme["hud.rule"], (self.rect.left, top), (self.rect.right, top)
            )
            self.draw_cells(surface, row, top, "text")

            if index == self.highlight_row:
                bar = pygame.Rect(self.rect.left, top + 4, 3, row_height - 8)
                pygame.draw.rect(surface, self.theme["accent"], bar)
