"""Algorithm Lab: pick an algorithm and a circuit, then step, play or rewind its trace.
Shows live counters and pseudocode with the active line; Dijkstra and A* side by side."""

import pygame

from srace.core.rules import load_rules
from srace.core.track_io import load_track
from srace.engine.bus import EventBus
from srace.engine.championship import Championship
from srace.engine.race import RaceEngine
from srace.fx.sfx_director import SFXDirector
from srace.ui.camera import Camera
from srace.ui.lab import data_replay, graph_replay
from srace.ui.lab.data_views import TableGrid, draw_bars, draw_greedy, draw_heap, draw_table
from srace.ui.lab.graph_view import draw_graph_state
from srace.ui.lab.live import LabData
from srace.ui.lab.panel import draw_panel, last_step
from srace.ui.lab.runs import ALGORITHMS, LabRun, run_algorithm
from srace.ui.layout import draw_hint
from srace.ui.menu_data import TRACKS_DIR, available_circuits
from srace.ui.scenes.base import Scene
from srace.ui.track_renderer import TrackRenderer

ALGORITHM_KEYS = list(ALGORITHMS)
HINT = "[ ] algorithm   C circuit   S data   Space play   Left/Right step   +/- speed   Esc back"


class AlgorithmLabScene(Scene):
    def __init__(
        self, app, race: RaceEngine | None = None, championship: Championship | None = None
    ) -> None:
        """A Racing or Dashboard screen can pass its live race or championship to step through."""
        super().__init__(app)
        self.lab = app.config["lab"]
        self.data = LabData(self.lab, load_rules(), race, championship)
        self.circuits = available_circuits()

        self.algorithm_index = 0
        self.circuit_index = 0
        self.speed_index = self.lab["default_speed_index"]

        self.is_playing = False
        self.step_index = 0
        self.step_clock = 0.0

        self.runs: list[LabRun] = []
        self.renderer: TrackRenderer | None = None
        self.sounds = SFXDirector(EventBus(), app.sound)
        self.path_offset = 0.0
        self.load()

    @property
    def algorithm(self) -> str:
        return ALGORITHM_KEYS[self.algorithm_index]

    @property
    def total_steps(self) -> int:
        longest = 0
        for run in self.runs:
            longest = max(longest, len(run.steps))

        return longest

    def load(self) -> None:
        if not self.circuits:
            return

        path = TRACKS_DIR / f"circuit_{self.circuits[self.circuit_index]}.json"
        inputs = self.data.inputs(load_track(path), self.app.settings["seed"])

        self.renderer = TrackRenderer(inputs.track, self.app.theme, self.app.config["track"])
        self.runs = run_algorithm(self.algorithm, inputs)
        self.step_index = 0
        self.is_playing = False

    def change_source(self) -> None:
        self.data.next_source()
        self.load()

    def change_algorithm(self, offset: int) -> None:
        self.algorithm_index = (self.algorithm_index + offset) % len(ALGORITHM_KEYS)
        self.load()

    def change_circuit(self) -> None:
        self.data.race = None
        self.circuit_index = (self.circuit_index + 1) % max(len(self.circuits), 1)
        self.load()

    def move_to(self, index: int) -> None:
        previous = self.step_index
        self.step_index = max(0, min(self.total_steps, index))

        if self.step_index > previous:
            self.play_step_sound()

    def play_step_sound(self) -> None:
        progress = self.step_index / max(self.total_steps, 1)
        if self.step_index == self.total_steps:
            self.sounds.lab_step("done", progress)
            return

        step = last_step(self.runs[-1], self.step_index)
        if step is not None:
            self.sounds.lab_step(step.kind, progress)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return

        actions = {
            pygame.K_ESCAPE: self.app.pop,
            pygame.K_SPACE: self.toggle_play,
            pygame.K_RIGHT: self.step_forward,
            pygame.K_LEFT: self.step_back,
            pygame.K_HOME: self.go_to_start,
            pygame.K_END: self.go_to_end,
            pygame.K_RIGHTBRACKET: self.next_algorithm,
            pygame.K_LEFTBRACKET: self.previous_algorithm,
            pygame.K_c: self.change_circuit,
            pygame.K_s: self.change_source,
            pygame.K_EQUALS: self.faster,
            pygame.K_PLUS: self.faster,
            pygame.K_KP_PLUS: self.faster,
            pygame.K_MINUS: self.slower,
            pygame.K_KP_MINUS: self.slower,
        }

        if event.key in actions:
            actions[event.key]()

    def step_forward(self) -> None:
        self.move_to(self.step_index + 1)

    def step_back(self) -> None:
        self.move_to(self.step_index - 1)

    def go_to_start(self) -> None:
        self.move_to(0)

    def go_to_end(self) -> None:
        self.move_to(self.total_steps)

    def next_algorithm(self) -> None:
        self.change_algorithm(1)

    def previous_algorithm(self) -> None:
        self.change_algorithm(-1)

    def faster(self) -> None:
        self.change_speed(1)

    def slower(self) -> None:
        self.change_speed(-1)

    def toggle_play(self) -> None:
        if self.step_index >= self.total_steps:
            self.step_index = 0

        self.is_playing = not self.is_playing

    def change_speed(self, offset: int) -> None:
        last = len(self.lab["speeds"]) - 1
        self.speed_index = max(0, min(last, self.speed_index + offset))

    def enter(self) -> None:
        self.app.sound.play_music("menu")

    def update(self, dt: float) -> None:
        if not self.app.settings["reduced_motion"]:
            self.path_offset += dt * self.lab["path_dot_speed"]

        if not self.is_playing:
            return

        self.step_clock += dt * self.lab["speeds"][self.speed_index]
        whole_steps = int(self.step_clock)
        self.step_clock -= whole_steps

        self.move_to(self.step_index + whole_steps)
        if self.step_index >= self.total_steps:
            self.is_playing = False

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        surface.fill(theme["bg.base"])

        if not self.runs:
            message = theme.text("NO CIRCUITS FOUND IN DATA/TRACKS", "display_bold", 28, "text")
            surface.blit(message, (48, 48))
            return

        view = pygame.Rect(0, 72, self.lab["panel_left"], surface.get_height() - 120)
        self.draw_runs(surface, view)
        self.draw_header(surface)
        draw_panel(surface, theme, self.lab, self.runs, self.step_index)
        draw_hint(surface, theme, self.app.config["menu"], HINT)

    def draw_runs(self, surface: pygame.Surface, view: pygame.Rect) -> None:
        width = view.width // len(self.runs)

        for position, run in enumerate(self.runs):
            pane = pygame.Rect(view.left + position * width, view.top, width, view.height)
            self.draw_run(surface.subsurface(pane), run)

    def draw_run(self, surface: pygame.Surface, run: LabRun) -> None:
        kind = ALGORITHMS[run.algorithm][1]
        index = min(self.step_index, len(run.steps))
        theme = self.app.theme
        area = surface.get_rect().inflate(-48, -48)

        if kind in ("graph", "compare"):
            camera_config = dict(self.app.config["camera"], min_zoom=self.lab["min_zoom"])
            camera = Camera(camera_config, surface.get_size())
            camera.fit(*self.renderer.bounds)
            is_compact = len(self.runs) > 1
            state = graph_replay.graph_state(run, index, self.lab["flash_steps"], is_compact)
            draw_graph_state(surface, self.renderer, camera, state, self.path_offset)
        elif kind == "bars":
            replay = (
                data_replay.merge_state
                if run.algorithm == "merge_sort"
                else data_replay.quick_state
            )
            draw_bars(surface, theme, area, replay(run, index))
        elif kind == "heap":
            draw_heap(surface, theme, area, data_replay.heap_state(run, index))
        elif kind == "table":
            self.draw_table_run(surface, area, run, index)
        else:
            draw_greedy(
                surface, theme, area, data_replay.greedy_state(run, index), run.data["budget"]
            )

        if len(self.runs) > 1:
            surface.blit(
                theme.text(ALGORITHMS[run.algorithm][0].upper(), "display_bold", 22, "text"),
                (16, 8),
            )

    def draw_table_run(
        self, surface: pygame.Surface, area: pygame.Rect, run: LabRun, index: int
    ) -> None:
        if run.algorithm == "dp_knapsack":
            rows = len(run.data["items"]) + 1
            columns = run.data["budget"] + 1
        else:
            rows = run.data["rows"]
            columns = run.data["columns"]

        table_area = pygame.Rect(area.left, area.top, area.width, area.height - 40)
        grid = TableGrid(table_area, rows, columns)
        state = data_replay.table_state(run, index)
        draw_table(surface, self.app.theme, grid, state, self.lab["min_shade"])

    def draw_header(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        title = ALGORITHMS[self.algorithm][0].upper()
        surface.blit(theme.text(title, "display_bold", 40, "text"), (24, 16))

        circuit = self.renderer.track.name.upper()
        source = self.data.title
        speed = self.lab["speeds"][self.speed_index]
        status = "PLAYING" if self.is_playing else "PAUSED"
        step = f"STEP {self.step_index}/{self.total_steps}"
        detail = f"{circuit}   {source}   {step}   {speed} STEPS/S   {status}"
        surface.blit(theme.text(detail, "display", 18, "text.muted"), (300, 32))
