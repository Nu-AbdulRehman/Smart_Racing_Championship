"""Championship Dashboard: race result, standings, sort switch with comparisons and time,
the agreement check, a top-k slider and the podium after the final race."""

import random

import pygame

from srace.core.models import RaceResult
from srace.core.rules import load_rules
from srace.core.track_io import Track
from srace.engine.bus import EventBus
from srace.engine.championship import Championship, championship_tracks
from srace.engine.headless import default_entrants, run_race
from srace.fx.tween import out_back
from srace.fx.vfx import VFXDirector
from srace.ui.camera import Camera
from srace.ui.dashboard_view import (
    SORT_NAMES,
    SortReport,
    draw_podium,
    measure_standings,
    result_rows,
    standing_rows,
)
from srace.ui.layout import draw_hint, draw_title
from srace.ui.scenes.base import Scene
from srace.ui.widgets.button import Button
from srace.ui.widgets.focus_list import FocusList
from srace.ui.widgets.selector import Selector
from srace.ui.widgets.slider import Slider
from srace.ui.widgets.table import Table

SORT_METHODS = list(SORT_NAMES)
RESULT_COLUMNS = [("Pos", 50), ("Racer", 140), ("Time", 110), ("Pts", 60)]
STANDING_COLUMNS = [("Pos", 50), ("Racer", 140), ("Pts", 60), ("Wins", 60), ("Pos sum", 80)]
STANDING_COLUMNS.append(("Best lap", 100))


class DashboardScene(Scene):
    def __init__(self, app, seed: int = 0, tracks: list[Track] | None = None) -> None:
        super().__init__(app)
        self.layout = app.config["dashboard"]
        self.rules = load_rules()
        self.seed = seed
        self.tracks = tracks if tracks is not None else championship_tracks()

        racers = []
        for racer, _ in default_entrants(self.tracks[0], self.rules):
            racers.append(racer)

        # The champion event drives the podium rise and the confetti.
        bus = EventBus()
        camera = Camera(app.config["camera"], app.screen.get_size())
        self.vfx = VFXDirector(bus, app.theme, camera, app.settings, random.Random(seed))
        self.championship = Championship(self.rules, racers, bus)
        self.names = {racer.racer_id: racer.name for racer in racers}
        self.last_results: list[RaceResult] = []

        self.sort_index = 0
        self.k = self.layout["default_k"]
        self.is_race_requested = False
        self.is_waiting_shown = False

        self.report = measure_standings(self.championship, "merge")
        self.build_widgets()

    @property
    def round_number(self) -> int:
        return len(self.championship.rounds)

    @property
    def is_over(self) -> bool:
        return self.round_number == len(self.tracks)

    def build_widgets(self) -> None:
        config = self.app.config["widgets"]
        left = self.layout["left"]
        top = self.layout["controls_top"]

        options = [SORT_NAMES[method] for method in SORT_METHODS]
        sort_picker = Selector(self.app.theme, config, (left, top), "sort", options, 0, self.pick)
        count = len(self.championship.entries)
        k_slider = Slider(
            self.app.theme, config, (left, top + 46), "top k", (1, count, 1), self.k, self.set_k
        )

        self.next_button = Button(self.app.theme, config, (left, top + 92), "Next race", self.ask)
        lab = Button(self.app.theme, config, (left + 240, top + 92), "Lab", self.open_lab)
        back = Button(self.app.theme, config, (left, top + 138), "Back", self.app.pop)

        widgets = [self.next_button, lab, sort_picker, k_slider, back]
        self.focus = FocusList(widgets, self.app.play_ui)

    def open_lab(self) -> None:
        """Steps the sorts and top-k through these standings in the Algorithm Lab."""
        self.app.open_screen("algorithm_lab", championship=self.championship)

    def pick(self, index: int) -> None:
        self.sort_index = index
        self.refresh()

    def set_k(self, value: float) -> None:
        self.k = int(value)

    def refresh(self) -> None:
        self.report = measure_standings(self.championship, SORT_METHODS[self.sort_index])

    def ask(self) -> None:
        if self.is_over:
            self.app.pop()
            return

        self.is_race_requested = True

    def run_next_race(self) -> None:
        """The Racing screen plays the round when it is registered; otherwise it runs headless."""
        self.is_race_requested = False
        self.is_waiting_shown = False
        track = self.tracks[self.round_number]

        if "racing" in self.app.screens:
            laps = self.rules.race.laps
            options = {"circuit": track.name, "laps": laps, "seed": self.seed}
            # The Racing screen projects its top-k from these standings.
            options["championship"] = self.championship
            self.app.open_screen("racing", preset="balanced", on_finish=self.record, **options)
            return

        self.record(run_race(track, self.rules).results)

    def record(self, results: list[RaceResult]) -> None:
        self.championship.record_race(results)
        self.last_results = results
        self.refresh()

        if self.is_over:
            self.championship.finish()
            self.next_button.text = "Done"
            self.app.sound.play("champion")

    def enter(self) -> None:
        self.app.sound.play_music("dashboard")

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.pop()
            return

        self.focus.handle_event(event)

    def update(self, dt: float) -> None:
        self.focus.update(dt)
        self.vfx.update(dt)

        # Runs after one frame has shown the waiting line, so the window never looks frozen.
        if self.is_race_requested and self.is_waiting_shown:
            self.run_next_race()

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        menu = self.app.config["menu"]
        surface.fill(theme["bg.base"])

        draw_title(surface, theme, menu, "Championship", self.subtitle())
        self.draw_tables(surface)
        self.draw_sort_line(surface, self.report)
        self.focus.draw(surface)

        if self.is_over:
            draw_podium(surface, theme, self.layout, self.report.standings[:3], self.podium_rise())

        self.vfx.draw_screen(surface)

        if self.is_race_requested:
            self.draw_section(surface, "RACING...", self.layout["left"], self.layout["top"] - 30)
            self.is_waiting_shown = True

        draw_hint(
            surface, theme, menu, "Up/Down choose   Left/Right change   Enter select   Esc back"
        )

    def podium_rise(self) -> float:
        rising = self.vfx.active("podium")
        if not rising or self.vfx.is_reduced_motion:
            return 1.0

        return max(0.0, out_back(rising[0].progress))

    def subtitle(self) -> str:
        total = len(self.tracks)
        if self.is_over:
            return f"Champion: {self.report.standings[0].name}"

        upcoming = self.tracks[self.round_number].name
        return f"Round {self.round_number + 1} of {total}: {upcoming}"

    def draw_section(self, surface: pygame.Surface, text: str, left: int, top: int) -> None:
        label = self.app.theme.text(text, "display", self.layout["section_size"], "text.muted")
        surface.blit(label, (left, top))

    def draw_tables(self, surface: pygame.Surface) -> None:
        widgets = self.app.config["widgets"]
        left = self.layout["left"]
        top = self.layout["top"]

        self.draw_section(surface, "LAST RACE", left, top)
        results = Table(self.app.theme, widgets, (left, top + 24), RESULT_COLUMNS)
        results.set_rows(result_rows(self.last_results, self.names))
        results.draw(surface)

        standings_left = self.layout["standings_left"]
        self.draw_section(surface, f"STANDINGS  (TOP {self.k} MARKED)", standings_left, top)
        standings = Table(self.app.theme, widgets, (standings_left, top + 24), STANDING_COLUMNS)
        standings.set_rows(standing_rows(self.report.standings))
        standings.draw(surface)
        self.mark_top_k(surface, standings)

    def mark_top_k(self, surface: pygame.Surface, standings: Table) -> None:
        """Accent bars beside the k best, taken from the top-k function, not the sort."""
        top_ids = []
        for entry in self.championship.top_k(self.k):
            top_ids.append(entry.racer_id)

        row_height = self.app.config["widgets"]["row_height"]
        for index, entry in enumerate(self.report.standings):
            if entry.racer_id in top_ids:
                top = standings.rect.top + row_height * (index + 1)
                bar = pygame.Rect(standings.rect.left - 8, top + 4, 3, row_height - 8)
                pygame.draw.rect(surface, self.app.theme["accent"], bar)

    def draw_sort_line(self, surface: pygame.Surface, report: SortReport) -> None:
        agreement = "ALL THREE SORTS AGREE" if report.is_agreed else "SORTS DISAGREE"
        name = SORT_NAMES[report.method].upper()
        line = f"{name}   {report.comparisons} COMPARISONS   {report.milliseconds:.3f} MS   "
        top = self.layout["top"] + 24 + 6 * self.app.config["widgets"]["row_height"]

        text = self.app.theme.text(line + agreement, "display", 16, "text")
        surface.blit(text, (self.layout["standings_left"], top))
