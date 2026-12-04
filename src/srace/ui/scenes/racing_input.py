"""Keyboard and mouse for the Racing screen. Every action only queues an order on the
player's driver, asks the engine for nitro, or changes what the screen shows."""

import math

import pygame

from srace.engine.pickup_planner import PickupPlan, PickupPlanner
from srace.ui.race_overlays import planner_rows

PLAYER_ID = 0
EXIT_KEYS = (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4)


class RacingInput:
    """Mixed into RacingScene, whose engine, player driver and panels it works on."""

    def handle_event(self, event: pygame.event.Event) -> None:
        if self.engine.is_finished:
            self.handle_results_event(event)
        elif self.is_paused:
            self.handle_pause_event(event)
        elif event.type == pygame.KEYDOWN:
            self.handle_key(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self.handle_click(event)
        elif event.type == pygame.MOUSEWHEEL:
            self.zoom(event.y)
        elif event.type == pygame.VIDEORESIZE:
            self.camera.resize(self.app.screen.get_size())

    def handle_results_event(self, event: pygame.event.Event) -> None:
        is_key = event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE)
        is_click = event.type == pygame.MOUSEBUTTONDOWN and event.button == 1

        if is_key or is_click:
            self.finish()

    def handle_pause_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.resume()
            return

        self.pause_menu.handle_event(event)

    def handle_key(self, key: int) -> None:
        actions = {
            pygame.K_ESCAPE: self.pause,
            pygame.K_SPACE: self.use_nitro,
            pygame.K_r: self.accept_refuel,
            pygame.K_LEFT: self.less_fuel,
            pygame.K_RIGHT: self.more_fuel,
            pygame.K_p: self.cycle_preset,
            pygame.K_TAB: self.toggle_planner,
            pygame.K_k: self.toggle_top_k,
            pygame.K_g: self.toggle_pickups,
            pygame.K_f: self.follow_pickups,
            pygame.K_l: self.open_lab,
            pygame.K_t: self.toggle_theme,
        }

        if key in EXIT_KEYS:
            self.pick_exit(EXIT_KEYS.index(key))
        elif key in actions:
            actions[key]()

    def handle_click(self, event: pygame.event.Event) -> None:
        if event.button != 1:
            return

        radius = self.layout["arrow_hit_radius"]
        for index, arrow in enumerate(self.arrows):
            if math.dist(event.pos, arrow.tip) <= radius:
                self.pick_exit(index)
                return

    def zoom(self, wheel: int) -> None:
        step = self.app.config["camera"]["zoom_step"]
        factor = step if wheel > 0 else 1 / step

        self.camera.set_zoom(self.camera.zoom * factor)

    def pause(self) -> None:
        self.is_paused = True

    def use_nitro(self) -> None:
        if self.countdown <= 0:
            self.engine.request_nitro(PLAYER_ID)

    def pick_exit(self, index: int) -> None:
        if index < len(self.arrows):
            self.player.choose_exit(self.arrows[index].edge_id)

    def accept_refuel(self) -> None:
        self.refuel.accept(self.player)

    def less_fuel(self) -> None:
        self.refuel.adjust(self.engine, -1)

    def more_fuel(self) -> None:
        self.refuel.adjust(self.engine, 1)

    def toggle_theme(self) -> None:
        self.app.switch_theme(self.app.theme.toggled_name())

    def cycle_preset(self) -> None:
        names = self.player.preset_names()
        following = names[(names.index(self.player.preset) + 1) % len(names)]
        self.player.set_preset(self.engine, self.player_racer(), following)

        if self.panel == "planner":
            self.panel_data = planner_rows(self.engine, self.player_racer(), self.book)

    def toggle_planner(self) -> None:
        self.toggle_panel("planner")

    def toggle_top_k(self) -> None:
        self.toggle_panel("top_k")

    def toggle_pickups(self) -> None:
        self.toggle_panel("pickups")

    def follow_pickups(self) -> None:
        """Drives the DP's pickup plan while the pickup panel shows it."""
        if self.panel != "pickups":
            return

        # The race kept moving while the panel was open, so plan again from where the car is now.
        plan = self.plan_pickups()
        self.panel_data = plan
        if not plan.is_feasible:
            return

        self.player.follow(plan.route_edges, plan.stop_vertices)
        self.panel = None

    def toggle_panel(self, name: str) -> None:
        if self.panel == name:
            self.panel = None
            return

        self.panel = name
        racer = self.player_racer()
        if name == "planner":
            self.panel_data = planner_rows(self.engine, racer, self.book)
        elif name == "pickups":
            self.panel_data = self.plan_pickups()

    def plan_pickups(self) -> PickupPlan:
        racer = self.player_racer()
        planner = PickupPlanner(self.engine, racer, self.player.route, self.player.model)
        return planner.plan()

    def open_lab(self) -> None:
        self.app.open_screen("algorithm_lab", race=self.engine)
