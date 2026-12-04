"""Track Explorer / Route Planner: inspect a circuit, compare routes and review resources.
Left click picks FROM, right click picks TO, B closes or reopens the road under the mouse."""

import random
from dataclasses import asdict

import pygame

from srace.core.graph import EdgeStatus
from srace.ui.camera import Camera
from srace.ui.explorer.analysis import nearest_edge, nearest_vertex
from srace.ui.explorer.effects import ExplorerEffects
from srace.ui.explorer.panels import band_title, draw_lines, panel_lines, vertex_name
from srace.ui.explorer.state import CUSTOM, WEIGHT_NAMES, load_explorer_state
from srace.ui.explorer.view import draw_map
from srace.ui.menu_data import available_circuits
from srace.ui.scenes.base import Scene
from srace.ui.track_renderer import TrackRenderer
from srace.ui.widgets.focus_list import FocusList
from srace.ui.widgets.slider import Slider
from srace.ui.widgets.table import Table

PAN_KEYS = {pygame.K_a: (1, 0), pygame.K_d: (-1, 0), pygame.K_w: (0, 1), pygame.K_s: (0, -1)}
ZOOM_IN_KEYS = (pygame.K_EQUALS, pygame.K_PLUS, pygame.K_KP_PLUS)
ZOOM_OUT_KEYS = (pygame.K_MINUS, pygame.K_KP_MINUS)
START_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)
HINT = (
    "LEFT CLICK FROM   RIGHT CLICK TO   DRAG / WASD PAN   WHEEL ZOOM   B CLOSE ROAD   "
    "C CIRCUIT   X REJECTED   ENTER RACE   ESC BACK"
)


class TrackExplorerScene(Scene):
    def __init__(
        self,
        app,
        circuit: str | None = None,
        laps: int | None = None,
        preset: str = "balanced",
        seed: int | None = None,
    ) -> None:
        super().__init__(app)
        self.config = app.config["explorer"]
        self.circuits = available_circuits()
        self.laps = laps

        self.seed = app.settings["seed"] if seed is None else seed
        self.rng = random.Random(self.seed)
        self.is_pressing = False
        self.moved = 0.0

        self.last_circuit = circuit or self.circuits[0]
        self.load(self.last_circuit, preset)

    def load(self, circuit: str, preset: str) -> None:
        self.circuit = circuit
        self.state = load_explorer_state(circuit, self.config, preset, self.laps)
        self.renderer = TrackRenderer(self.state.track, self.app.theme, self.app.config["track"])

        self.layout(self.app.screen.get_size())
        self.camera = Camera(self.app.config["camera"], self.map_rect.size)
        self.camera.fit(*self.renderer.bounds)
        self.effects = ExplorerEffects(self.app, self.state.graph, self.camera, self.seed)

    def layout(self, size: tuple[int, int]) -> None:
        width, height = size
        config = self.config
        map_width = max(1, width - config["panel_width"])
        map_height = max(1, height - config["table_height"])

        self.map_rect = pygame.Rect(0, 0, map_width, map_height)
        self.panel_left = self.map_rect.right + config["margin"]
        self.band_top = self.map_rect.bottom + config["margin"] // 2

        self.build_widgets()

    def build_widgets(self) -> None:
        widgets_config = self.app.config["widgets"]
        columns = []
        for heading, width in self.config["columns"]:
            columns.append((heading, width))

        table_top = self.band_top + self.config["line_gap"]
        position = (self.config["margin"], table_top)
        self.table = Table(self.app.theme, self.config["table"], position, columns)

        sliders = []
        for index, name in enumerate(WEIGHT_NAMES):
            top = table_top + index * self.config["slider_gap"]
            sliders.append(self.make_slider((self.panel_left, top), name, widgets_config))

        self.focus = FocusList(sliders, self.app.play_ui)

    def make_slider(self, position: tuple[int, int], name: str, widgets_config: dict) -> Slider:
        def change(value: float) -> None:
            before = self.state.selected_path()
            self.state.set_weight(name, value)
            self.effects.route_changed(before, self.state.selected_path(), "Custom route")

        value = getattr(self.state.custom_weights, name)
        value_range = tuple(self.config["weight_range"])

        return Slider(self.app.theme, widgets_config, position, name, value_range, value, change)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.VIDEORESIZE:
            self.layout(event.size)
            self.camera.resize(self.map_rect.size)
            return

        if event.type == pygame.KEYDOWN and self.handle_key(event.key):
            return

        if not self.focus.handle_event(event):
            self.handle_mouse(event)

    def handle_key(self, key: int) -> bool:
        """Returns True when the key was used, so it does not reach the sliders."""
        if key == pygame.K_ESCAPE:
            self.app.pop()
        elif key == pygame.K_t:
            self.app.switch_theme(self.app.theme.toggled_name())
        elif key in ZOOM_IN_KEYS:
            self.camera.zoom_in()
        elif key in ZOOM_OUT_KEYS:
            self.camera.zoom_out()
        elif key == pygame.K_p:
            self.change_preset()
        elif key == pygame.K_c:
            self.next_circuit()
        elif key == pygame.K_x:
            self.toggle_rejected()
        elif key == pygame.K_b:
            self.toggle_road_at(pygame.mouse.get_pos())
        elif key in START_KEYS:
            self.start_race()
        else:
            return False

        return True

    def handle_mouse(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and self.map_rect.collidepoint(event.pos):
            if event.button == 1:
                self.is_pressing = True
                self.moved = 0.0
            elif event.button == 3:
                self.pick(event.pos, is_source=False)

        elif event.type == pygame.MOUSEMOTION and self.is_pressing:
            self.camera.pan_screen(*event.rel)
            self.moved += abs(event.rel[0]) + abs(event.rel[1])

        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.is_pressing:
            self.is_pressing = False
            if self.moved < self.config["drag_threshold"]:
                self.pick(event.pos, is_source=True)

        elif event.type == pygame.MOUSEWHEEL:
            self.zoom_with_wheel(event.y)

    def zoom_with_wheel(self, direction: int) -> None:
        anchor = self.map_point(pygame.mouse.get_pos())

        if direction > 0:
            self.camera.zoom_in(anchor)
        elif direction < 0:
            self.camera.zoom_out(anchor)

    def map_point(self, screen_position: tuple[int, int]) -> tuple[int, int]:
        return screen_position[0] - self.map_rect.x, screen_position[1] - self.map_rect.y

    def world_point(self, screen_position: tuple[int, int]) -> tuple[float, float]:
        return self.camera.screen_to_world(*self.map_point(screen_position))

    def pick(self, screen_position: tuple[int, int], is_source: bool) -> None:
        radius = self.config["pick_radius"] / self.camera.zoom
        vertex_id = nearest_vertex(self.state.graph, self.world_point(screen_position), radius)
        if vertex_id is None:
            return

        before = self.state.selected_path()
        if is_source:
            self.state.select_source(vertex_id)
        else:
            self.state.select_target(vertex_id)

        self.announce_route(before, f"Route to {vertex_name(self.state.target)}")

    def announce_route(self, before: list[int], label: str) -> None:
        if not self.effects.route_changed(before, self.state.selected_path(), label):
            self.app.play_ui("ui_click")

    def change_preset(self) -> None:
        before = self.state.selected_path()
        self.state.cycle_preset()
        self.announce_route(before, f"{self.state.preset} route")

    def toggle_road_at(self, screen_position: tuple[int, int]) -> None:
        if not self.map_rect.collidepoint(screen_position):
            return

        radius = self.config["pick_radius"] / self.camera.zoom
        edge_id = nearest_edge(self.state.graph, self.world_point(screen_position), radius)
        if edge_id is None:
            return

        # The road event goes last, so its event line is the one left showing.
        before = self.state.selected_path()
        self.state.toggle_road(edge_id)
        self.effects.route_changed(before, self.state.selected_path(), "Reroute")

        is_blocked = self.state.graph.edges[edge_id].status == EdgeStatus.BLOCKED
        self.effects.road_toggled(edge_id, is_blocked)

    def next_circuit(self) -> None:
        index = -1
        if self.circuit in self.circuits:
            index = self.circuits.index(self.circuit)

        self.last_circuit = self.circuits[(index + 1) % len(self.circuits)]
        self.load(self.last_circuit, self.state.preset)
        self.app.play_ui("ui_click")

    def toggle_rejected(self) -> None:
        """Challenge 1: show the saved rejected candidate and why the validator refused it."""
        rejected = self.config["rejected_track"]
        if self.circuit == rejected:
            self.load(self.last_circuit, self.state.preset)
        else:
            self.load(rejected, self.state.preset)

        self.app.play_ui("ui_click")

    def start_race(self) -> None:
        if self.circuit == self.config["rejected_track"]:
            self.app.play_ui("ui_back")
            return

        # The Custom preset has no entry in the preset book, so its weights travel with it.
        state = self.state
        options = {"circuit": self.circuit, "laps": state.laps, "preset": state.preset}
        if state.preset == CUSTOM:
            options["custom_weights"] = asdict(state.custom_weights)

        self.app.open_screen("racing", seed=self.seed, **options)

    def update(self, dt: float) -> None:
        pressed = pygame.key.get_pressed()
        speed = self.app.config["camera"]["pan_speed"] * dt

        for key, (dx, dy) in PAN_KEYS.items():
            if pressed[key]:
                self.camera.pan_screen(dx * speed, dy * speed)

        self.camera.update(dt, self.rng)
        self.focus.update(dt)
        self.effects.update(dt)

    def draw(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        surface.fill(theme["bg.base"])

        map_surface = surface.subsurface(self.map_rect)
        fraction = self.effects.redraw_fraction()
        draw_map(map_surface, self.renderer, self.camera, self.state, fraction)

        self.effects.draw(map_surface)
        self.draw_map_text(surface)

        top_left = (self.panel_left, self.config["margin"])
        draw_lines(surface, theme, panel_lines(self.state, self.config), top_left, self.config)
        self.draw_band(surface)

    def draw_map_text(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        margin = self.config["margin"]

        title = theme.text("TRACK EXPLORER", "display_bold", self.config["title_size"], "text")
        surface.blit(title, (margin, margin))

        hint = theme.text(HINT, "body", self.app.config["menu"]["hint_size"], "text.muted")
        surface.blit(hint, hint.get_rect(bottomleft=(margin, self.map_rect.bottom - margin // 2)))

        right, bottom = self.map_rect.right, self.map_rect.bottom
        pygame.draw.line(surface, theme["hud.rule"], (right, 0), (right, bottom))
        pygame.draw.line(surface, theme["hud.rule"], (0, bottom), (surface.get_width(), bottom))

    def draw_band(self, surface: pygame.Surface) -> None:
        theme = self.app.theme
        size = self.config["text_size"]

        text, token = band_title(self.state)
        surface.blit(
            theme.text(text, "display", size, token), (self.config["margin"], self.band_top)
        )

        weights = theme.text("CUSTOM PRESET WEIGHTS", "display", size, "text")
        surface.blit(weights, (self.panel_left, self.band_top))

        rows, highlight = self.state.table_rows()
        self.table.set_rows(rows, highlight)
        self.table.draw(surface)
        self.focus.draw(surface)
