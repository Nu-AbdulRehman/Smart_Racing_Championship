"""Racing screen: one race with the player and three opponents, the HUD and the overlays.
Input only queues orders on the player's driver or asks the engine for nitro."""

import math
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pygame

from srace.core.cost import CostWeights, load_presets, reference_from_dict
from srace.core.models import RaceResult
from srace.core.rules import load_rules
from srace.core.track_io import Track, load_track
from srace.engine.bus import EventBus, GameEvent, GameEventType
from srace.engine.championship import Championship
from srace.engine.headless import default_entrants
from srace.engine.player import PlayerDriver, decision_vertex, exits_from
from srace.engine.race import RaceEngine
from srace.ui.camera import Camera
from srace.ui.hud import Hud
from srace.ui.menu_data import TRACKS_DIR
from srace.ui.race_effects import RaceEffects
from srace.ui.race_hud_state import RefuelPrompt, hud_state
from srace.ui.race_overlays import Overlays, pause_menu, projected_rows
from srace.ui.race_view import ExitArrow, RaceView
from srace.ui.scenes.base import Scene
from srace.ui.scenes.racing_input import PLAYER_ID, RacingInput
from srace.ui.track_renderer import TrackRenderer

HINT = (
    "Space nitro  R refuel  P preset  1-4 exit  Tab routes  G pickups  F follow  K top-k  "
    "L lab  T theme  Esc pause"
)


def track_file(circuit: str, tracks_dir: Path = TRACKS_DIR) -> Path:
    """A circuit by file name (harbor), display name (Harbor Loop) or a track file path."""
    named = tracks_dir / f"circuit_{circuit}.json"
    if named.exists():
        return named

    if circuit.endswith(".json") and Path(circuit).exists():
        return Path(circuit)

    for path in sorted(tracks_dir.glob("circuit_*.json")):
        if load_track(path).name == circuit:
            return path

    raise FileNotFoundError(f"no circuit called {circuit!r}")


class RacingScene(RacingInput, Scene):
    def __init__(
        self,
        app,
        circuit: str,
        laps: int | None = None,
        preset: str = "balanced",
        seed: int = 0,
        on_finish: Callable[[list[RaceResult]], None] | None = None,
        championship: Championship | None = None,
        custom_weights: dict[str, float] | None = None,
    ) -> None:
        super().__init__(app)
        self.layout = app.config["racing"]
        self.rules = load_rules()
        self.book = load_presets()

        self.path = track_file(circuit)
        self.laps = laps
        self.seed = seed
        self.on_finish = on_finish
        self.championship = championship

        # The Track Explorer's Custom preset arrives as five weights.
        self.custom = None
        if custom_weights is not None:
            self.custom = CostWeights(**custom_weights)

        self.hud = Hud(app.theme, self.layout["hud"])
        self.overlays = Overlays(app.theme, self.layout)
        self.start_race(preset)

    def load_track(self) -> Track:
        """A fresh copy each race, because a race changes road states on its graph."""
        track = load_track(self.path)
        if self.laps is not None:
            track = replace(track, laps=self.laps)

        return track

    def start_race(self, preset: str) -> None:
        self.track = self.load_track()
        reference = reference_from_dict(self.track.reference)
        factor = self.rules.fuel.difficulty_factor
        self.player = PlayerDriver(self.book, reference, factor, preset, self.custom)

        self.bus = EventBus()
        entrants = default_entrants(self.track, self.rules, self.player)
        self.engine = RaceEngine(self.rules, self.track, entrants, self.bus)
        self.names = {slot.racer.racer_id: slot.racer.name for slot in self.engine.slots}

        self.start_view()
        self.start_effects()
        self.reset_state()

    def start_view(self) -> None:
        self.renderer = TrackRenderer(self.track, self.app.theme, self.app.config["track"])
        self.view = RaceView(self.track.graph, self.app.theme, self.layout)

        self.camera = Camera(self.app.config["camera"], self.app.screen.get_size())
        start = self.track.graph.vertices[self.track.start_vertex]
        self.camera.center_on(start.x, start.y)
        self.camera.set_zoom(self.layout["zoom"])

    def start_effects(self) -> None:
        self.effects = RaceEffects(self.app, self.bus, self.track, self.camera, self.seed)
        self.vfx = self.effects.vfx

    def reset_state(self) -> None:
        self.countdown = float(self.layout["countdown_seconds"])
        self.clock = 0.0
        self.is_paused = False

        self.panel: str | None = None
        self.panel_data: list = []
        self.missed: int | None = None
        self.refuel = RefuelPrompt(self.layout["refuel_step"])

        self.arrows: list[ExitArrow] = []
        actions = [
            ("Resume", self.resume),
            ("Restart", self.restart),
            ("Quit race", self.quit_race),
        ]
        self.pause_menu = pause_menu(self.app, actions)
        self.snapshot = self.engine.snapshot()
        self.poses = self.view.poses(self.snapshot.racers)

        self.bus.subscribe(self.track_missed, GameEventType.CHECKPOINT_MISSED)
        self.bus.subscribe(self.track_missed, GameEventType.CHECKPOINT_PASSED)

    def track_missed(self, event: GameEvent) -> None:
        """The HUD's MISSED warning holds until the player passes the checkpoint it names."""
        if event.racer_id != PLAYER_ID:
            return

        if event.kind == GameEventType.CHECKPOINT_MISSED:
            self.missed = event.payload["index"]
        else:
            self.missed = None

    def enter(self) -> None:
        self.app.sound.play_music("race")

    def exit(self) -> None:
        self.effects.stop()

    def resume(self) -> None:
        self.is_paused = False

    def restart(self) -> None:
        self.effects.stop()
        self.start_race(self.player.preset)

    def quit_race(self) -> None:
        self.app.pop()

    def finish(self) -> None:
        """Hands the results to whoever opened the race, then closes the screen."""
        results = self.engine.results
        self.app.pop()

        if self.on_finish is not None:
            self.on_finish(results)

    def step(self, dt: float) -> None:
        if self.is_paused or self.countdown > 0 or self.engine.is_finished:
            return

        self.engine.step(dt)

    def update(self, dt: float) -> None:
        self.clock += dt
        self.run_countdown(dt)

        self.snapshot = self.engine.snapshot()
        self.poses = self.view.poses(self.snapshot.racers)
        self.follow_player()

        self.refuel.update(self.engine, self.player)
        self.update_arrows()

        self.effects.poses = self.poses
        self.effects.update(dt, self.snapshot, self.is_paused)
        if self.is_paused:
            self.pause_menu.update(dt)

    def run_countdown(self, dt: float) -> None:
        if self.countdown <= 0 or self.is_paused:
            return

        before = math.ceil(self.countdown)
        self.countdown -= dt
        after = math.ceil(self.countdown)

        if after != before:
            self.effects.countdown_beep(is_go=after <= 0)

    def follow_player(self) -> None:
        pose = self.poses[PLAYER_ID]
        angle = math.radians(pose.heading)
        self.camera.follow(pose.x, pose.y, math.cos(angle), math.sin(angle))

    def player_racer(self):
        return self.engine.slot_of(PLAYER_ID).racer

    def update_arrows(self) -> None:
        racer = self.player_racer()
        vertex_id = decision_vertex(self.track.graph, racer)
        exits = exits_from(self.track.graph, vertex_id)

        self.arrows = []
        if len(exits) > 1 and not self.engine.is_finished:
            self.arrows = self.view.exit_arrows(self.camera, vertex_id, exits)

    def draw(self, surface: pygame.Surface) -> None:
        self.draw_world(surface)
        self.draw_screen(surface)

    def draw_world(self, surface: pygame.Surface) -> None:
        self.renderer.draw(surface, self.camera, self.vfx.hatch_fractions())
        self.renderer.draw_route(surface, self.camera, self.player.route)
        self.draw_next_gate(surface)

        self.effects.draw_road(surface, self.view)
        self.vfx.draw_world(surface, self.camera)

        racers = self.snapshot.racers
        self.view.draw_cars(surface, self.camera, racers, self.poses)
        self.view.draw_tags(surface, self.camera, racers, self.poses, self.engine.is_finished)

        if self.arrows:
            vertex_id = decision_vertex(self.track.graph, self.player_racer())
            self.view.draw_arrows(surface, self.camera, vertex_id, self.arrows)

    def draw_next_gate(self, surface: pygame.Surface) -> None:
        player = self.snapshot.racers[PLAYER_ID]
        pulse = 0.0
        if not self.app.settings["reduced_motion"]:
            pulse = 0.5 + 0.5 * math.sin(self.clock * self.layout["ring_pulse_hz"] * math.tau)

        self.renderer.draw_ring(surface, self.camera, player.next_target, pulse)

    def draw_screen(self, surface: pygame.Surface) -> None:
        pose = self.poses[PLAYER_ID]
        state = hud_state(self.engine, self.snapshot, pose, self.player.preset, self.missed, HINT)
        self.hud.draw(surface, state, self.clock)
        self.draw_panel(surface)

        if self.refuel.is_open:
            refuel = self.refuel
            self.overlays.refuel_prompt(
                surface, refuel.amount, refuel.recommended, refuel.is_accepted
            )

        self.vfx.draw_screen(surface)
        self.draw_modal(surface)

    def draw_panel(self, surface: pygame.Surface) -> None:
        if self.panel == "planner":
            self.overlays.planner(surface, self.panel_data, self.player.preset)
        elif self.panel == "pickups":
            self.overlays.pickups(surface, self.panel_data, self.rules.pickups.cost_unit)
        elif self.panel == "top_k":
            k = len(self.engine.slots)
            entries = projected_rows(self.engine, k, self.championship)
            self.overlays.top_k(surface, entries, self.championship is not None)

    def draw_modal(self, surface: pygame.Surface) -> None:
        if self.countdown > 0:
            self.overlays.countdown(surface, self.countdown)

        if self.is_paused:
            self.overlays.veil(surface, self.layout["veil_alpha"])
            self.pause_menu.draw(surface)

        if self.engine.is_finished:
            self.overlays.results(surface, self.engine.results, self.names)
