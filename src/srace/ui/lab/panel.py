"""The Lab's right-hand panel: pseudocode with the active line marked, then live counters."""

from typing import Any

import pygame

from srace.core.instrumentation import TraceStep
from srace.ui.lab.pseudocode import PSEUDOCODE, active_line
from srace.ui.lab.runs import ALGORITHMS, LabRun
from srace.ui.theme import Theme


def last_step(run: LabRun, step_index: int) -> TraceStep | None:
    index = min(step_index, len(run.steps))
    if index == 0:
        return None

    return run.steps[index - 1]


def draw_panel(
    surface: pygame.Surface, theme: Theme, lab: dict[str, Any], runs: list[LabRun], index: int
) -> None:
    left = lab["panel_left"] + 16
    top = 96
    run = runs[-1]
    step = last_step(run, index)

    highlighted = -1
    if step is not None:
        highlighted = active_line(run.algorithm, step.kind, step.payload)

    for line_number, line in enumerate(PSEUDOCODE[run.algorithm]):
        token = "text" if line_number == highlighted else "text.muted"
        if line_number == highlighted:
            pygame.draw.rect(surface, theme["accent"], (left - 10, top + 2, 3, 18))

        surface.blit(theme.text(line, "body", lab["code_size"], token), (left, top))
        top += 24

    draw_counters(surface, theme, lab, runs, index, (left, top + 24))


def draw_counters(
    surface: pygame.Surface,
    theme: Theme,
    lab: dict[str, Any],
    runs: list[LabRun],
    index: int,
    position: tuple[int, int],
) -> None:
    left, top = position
    size = lab["counter_size"]

    for run in runs:
        step = last_step(run, index)
        counts = step.counters if step is not None else {}
        heading = ALGORITHMS[run.algorithm][0].upper() + " COUNTERS"
        surface.blit(theme.text(heading, "display", size, "text.muted"), (left, top))
        top += 24

        for name, value in counts.items():
            line = f"{name.replace('_', ' ').upper()}  {value}"
            surface.blit(theme.text(line, "display_bold", size + 3, "text"), (left, top))
            top += 24

        top += 12
