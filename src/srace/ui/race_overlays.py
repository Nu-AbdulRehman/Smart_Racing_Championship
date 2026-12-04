"""Racing screen overlays: refuel prompt, route planner, projected top-k, countdown, pause veil
and the result table. Data helpers here only read the race; drawing never changes it."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pygame

from srace.algorithms.routing import plan_route
from srace.core.cost import PresetBook, reference_from_dict
from srace.core.models import ChampionshipEntry, Racer, RaceResult
from srace.engine.autopilot import route_time
from srace.engine.championship import Championship, projected_top_k
from srace.engine.pickup_planner import PickupOption, PickupPlan
from srace.engine.progress import positions
from srace.engine.race import RaceEngine
from srace.engine.resources import route_fuel
from srace.ui.hud import format_time
from srace.ui.theme import Theme
from srace.ui.widgets.button import Button
from srace.ui.widgets.focus_list import FocusList


@dataclass(slots=True, frozen=True)
class PlannerRow:
    preset: str
    time: float
    distance: float
    fuel: int
    is_feasible: bool


def planner_rows(engine: RaceEngine, racer: Racer, book: PresetBook) -> list[PlannerRow]:
    """The rest of the race planned under every preset, from where the car can next turn."""
    reference = reference_from_dict(engine.track.reference)
    factor = engine.rules.fuel.difficulty_factor
    graph = engine.graph
    rows = []

    for name in book.presets:
        model = book.model(name, reference, factor)
        plan = plan_route(graph, engine.route_request(racer), model)
        edges = plan.route_edges()

        distance = 0.0
        for edge_id in edges:
            distance += graph.edges[edge_id].distance

        time = route_time(graph, edges, model)
        fuel = route_fuel(graph, edges, engine.rules)
        rows.append(PlannerRow(name, time, distance, fuel, plan.is_feasible))

    return rows


def projected_rows(
    engine: RaceEngine, k: int, championship: Championship | None = None
) -> list[ChampionshipEntry]:
    """Championship points if the race ended now; a fresh table outside a championship."""
    racers = []
    for slot in engine.slots:
        racers.append(slot.racer)

    if championship is None:
        championship = Championship(engine.rules, racers)

    return projected_top_k(championship, positions(racers), k)


def pause_menu(app, actions: list[tuple[str, Callable[[], None]]]) -> FocusList:
    """A column of text buttons where the menus put theirs."""
    menu = app.config["menu"]
    top = menu["top"] + menu["item_gap"] * 2
    buttons = []

    for index, (text, action) in enumerate(actions):
        position = (menu["left"], top + menu["item_gap"] * index)
        buttons.append(Button(app.theme, app.config["widgets"], position, text, action))

    return FocusList(buttons, app.play_ui)


class Overlays:
    def __init__(self, theme: Theme, layout: dict[str, Any]) -> None:
        self.theme = theme
        self.layout = layout

    def line(self, surface, text: str, at: tuple[int, int], token: str = "text", size=None):
        size = size or self.layout["panel_size"]
        label = self.theme.text(text, "display", size, token)
        surface.blit(label, at)

    def veil(self, surface: pygame.Surface, alpha: int) -> None:
        color = self.theme["bg.base"]
        layer = pygame.Surface(surface.get_size(), pygame.SRCALPHA)

        layer.fill((color.r, color.g, color.b, alpha))
        surface.blit(layer, (0, 0))

    def refuel_prompt(self, surface, amount: int, recommended: int, is_accepted: bool) -> None:
        """Bottom centre, above the HUD rows: the DP's amount and how to change it."""
        if is_accepted:
            text, token = f"FUEL STOP  BUYING {amount}", "accent"
        else:
            step = self.layout["refuel_step"]
            text = f"FUEL STOP AHEAD  R BUY {amount}  LEFT/RIGHT ±{step}  DP {recommended}"
            token = "text"

        label = self.theme.text(text, "display_bold", self.layout["panel_size"] + 3, token)
        bottom = surface.get_height() - self.layout["hud"]["margin"] - self.layout["prompt_lift"]
        surface.blit(label, label.get_rect(midbottom=(surface.get_width() // 2, bottom)))

    def planner(self, surface, rows: list[PlannerRow], current: str) -> None:
        left = self.layout["hud"]["margin"]
        top = self.layout["hud"]["standings_top"]
        gap = self.layout["panel_row_gap"]
        width = self.layout["panel_column_width"]

        self.line(surface, "ROUTE PLANNER  REST OF RACE", (left, top), "text.muted")
        headers = ["PRESET", "TIME", "DISTANCE", "FUEL"]
        self.row(surface, headers, left, top + gap, width, "text.muted")

        for index, row in enumerate(rows, start=2):
            cells = planner_cells(row)
            token = "accent" if row.preset == current else "text"
            self.row(surface, cells, left, top + gap * index, width, token)

    def row(self, surface, cells: list[str], left: int, top: int, width: int, token: str):
        for column, cell in enumerate(cells):
            self.line(surface, cell, (left + column * width, top), token)

    def pickups(self, surface, plan: PickupPlan, cost_unit: float) -> None:
        """The knapsack items with the DP's picks and the greedy quick pick, in seconds."""
        left = self.layout["hud"]["margin"]
        top = self.layout["hud"]["standings_top"]
        gap = self.layout["panel_row_gap"]
        width = self.layout["panel_column_width"]

        title = f"PICKUP PLAN  DETOUR BUDGET {plan.budget * cost_unit:.0f} S"
        self.line(surface, title, (left, top), "text.muted")
        headers = ["PICKUP", "DETOUR", "GAIN", "DP", "QUICK PICK"]
        self.row(surface, headers, left, top + gap, width, "text.muted")

        for index, option in enumerate(plan.options, start=2):
            cells = pickup_cells(option, plan, cost_unit)
            self.row(surface, cells, left, top + gap * index, width, "text")

        dp_gain = plan.dp_value * cost_unit
        greedy_gain = plan.greedy_value * cost_unit
        action = "F FOLLOW DP" if plan.is_feasible else plan.reason.upper()

        footer = f"DP GAINS {dp_gain:.1f} S   QUICK PICK {greedy_gain:.1f} S   {action}"
        self.line(surface, footer, (left, top + gap * (len(plan.options) + 2)), "accent")

    def top_k(self, surface, entries: list[ChampionshipEntry], is_in_championship: bool):
        left = self.layout["hud"]["margin"]
        top = self.layout["hud"]["standings_top"]
        gap = self.layout["panel_row_gap"]

        title = "PROJECTED STANDINGS" if is_in_championship else "PROJECTED RACE POINTS"
        self.line(surface, f"{title}  TOP {len(entries)}", (left, top), "text.muted")

        for index, entry in enumerate(entries, start=1):
            text = f"{index}  {entry.name.upper()}  {entry.points} PTS"
            self.line(surface, text, (left, top + gap * index))

    def countdown(self, surface, seconds_left: float) -> None:
        number = max(1, int(seconds_left) + 1)
        label = self.theme.text(
            str(number), "display_bold", self.layout["countdown_size"], "accent"
        )

        surface.blit(label, label.get_rect(center=surface.get_rect().center))

    def results(self, surface, results: list[RaceResult], names: dict[int, str]) -> None:
        self.veil(surface, self.layout["veil_alpha"])
        left = surface.get_width() // 2 - 2 * self.layout["panel_column_width"]
        top = surface.get_height() // 4
        gap = self.layout["panel_row_gap"] + 6

        title = self.theme.text("RACE RESULT", "display_bold", self.layout["countdown_size"] // 2)
        surface.blit(title, (left, top - title.get_height()))

        width = self.layout["panel_column_width"]
        self.row(
            surface, ["POS", "RACER", "TIME", "BEST LAP"], left, top + gap, width, "text.muted"
        )
        for index, result in enumerate(results, start=2):
            self.row(surface, result_cells(result, names), left, top + gap * index, width, "text")

        hint = "ENTER CONTINUE"
        self.line(surface, hint, (left, top + gap * (len(results) + 3)), "text.muted")


def pickup_cells(option: PickupOption, plan: PickupPlan, cost_unit: float) -> list[str]:
    dp_mark = "TAKE" if option.item_id in plan.dp_chosen else "-"
    greedy_mark = "TAKE" if option.item_id in plan.greedy_chosen else "-"
    name = f"{option.kind.upper()} V{option.vertex_id}"

    detour = f"+{option.cost * cost_unit:.1f} S"
    gain = f"{option.benefit * cost_unit:.1f} S"
    return [name, detour, gain, dp_mark, greedy_mark]


def planner_cells(row: PlannerRow) -> list[str]:
    if not row.is_feasible:
        return [row.preset.upper(), "NO ROUTE", "-", "-"]

    return [row.preset.upper(), format_time(row.time), f"{row.distance:.0f} M", str(row.fuel)]


def result_cells(result: RaceResult, names: dict[int, str]) -> list[str]:
    if result.is_dnf:
        finish = "DNF"
    elif result.finish_time is None:
        finish = f"LAP {result.laps_done}"
    else:
        finish = format_time(result.finish_time)

    name = names.get(result.racer_id, str(result.racer_id)).upper()
    return [f"P{result.position}", name, finish, format_time(result.fastest_lap)]
