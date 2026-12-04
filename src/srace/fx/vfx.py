"""VFXDirector: turns bus events into particles, timed effect records and screen effects.
It holds no game logic; screens read `effects` to draw road paint changes they own."""

import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pygame

from srace.engine.bus import EventBus, GameEvent, GameEventType
from srace.fx.particles import ParticleSystem, load_presets
from srace.fx.screen_effects import draw_screen_effect
from srace.ui.camera import Camera
from srace.ui.theme import CONFIG_DIR, Theme

Locate = Callable[[GameEvent], tuple[float, float] | None]
Kind = GameEventType

# Records the racing screen draws on the road itself (hatch wipes, oil blobs, painted limits).
ROAD_EFFECTS = {
    "hatch_wipe_in",
    "hatch_wipe_out",
    "route_redraw",
    "shortcut_paint",
    "oil",
    "speed_limit",
    "station_paint",
}


@dataclass(slots=True, frozen=True)
class Spec:
    """What one bus event triggers; every field is optional."""

    burst: str | None = None
    effect: str | None = None
    line: str | None = None
    pulses: bool = False
    flash: bool = False
    trauma: bool = False
    confetti: bool = False
    ends: tuple[str, ...] = ()


CATALOGUE = {
    Kind.NITRO_START: Spec(burst="nitro", effect="nitro"),
    Kind.NITRO_PICKUP: Spec(burst="pickup", effect="nitro_pip"),
    Kind.CHECKPOINT_PASSED: Spec(burst="checkpoint", effect="checkpoint_ring", pulses=True),
    Kind.LAP_COMPLETE: Spec(effect="lap_banner", flash=True),
    Kind.ROAD_BLOCKED: Spec(effect="hatch_wipe_in", line="Road closed", trauma=True),
    Kind.ROAD_CLEARED: Spec(effect="hatch_wipe_out", line="Road cleared"),
    Kind.REROUTE: Spec(effect="route_redraw", line="Reroute"),
    Kind.SHORTCUT_OPEN: Spec(effect="shortcut_paint", line="Shortcut open"),
    Kind.SHORTCUT_CLOSE: Spec(effect="shortcut_paint", line="Shortcut closed"),
    Kind.OIL_SPILL: Spec(burst="oil", effect="oil", line="Oil spill"),
    Kind.SPEED_RESTRICTION: Spec(effect="speed_limit", line="Speed limit", pulses=True),
    Kind.STATION_ON: Spec(effect="station_paint", line="Fuel station open"),
    Kind.STATION_OFF: Spec(effect="station_paint", line="Fuel station closed"),
    Kind.REFUEL_START: Spec(burst="refuel", effect="refuel"),
    Kind.REFUEL_END: Spec(ends=("refuel", "fuel_low")),
    Kind.FUEL_LOW: Spec(effect="fuel_low", pulses=True),
    Kind.OUT_OF_FUEL: Spec(burst="puff", effect="dnf_fade", line="Out of fuel"),
    Kind.DNF: Spec(burst="puff", effect="dnf_fade", line="DNF"),
    Kind.RACE_FINISH: Spec(effect="finish_wipe"),
    Kind.CHAMPION: Spec(effect="podium", confetti=True),
}


@dataclass(slots=True)
class ActiveEffect:
    """A timed effect; duration None lasts until an event ends it (for example FUEL_LOW)."""

    name: str
    duration: float | None
    event: GameEvent
    position: tuple[float, float] | None = None
    text: str = ""
    is_pulsing: bool = False
    elapsed: float = 0.0

    @property
    def progress(self) -> float:
        if not self.duration:
            return 0.0

        return min(1.0, self.elapsed / self.duration)


def load_vfx_config(path: Path = CONFIG_DIR / "vfx.json") -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


class VFXDirector:
    def __init__(
        self,
        bus: EventBus,
        theme: Theme,
        camera: Camera | None,
        settings: dict[str, Any],
        rng: random.Random,
        locate: Locate | None = None,
        config: dict[str, Any] | None = None,
    ) -> None:
        self.config = config or load_vfx_config()
        self.theme = theme
        self.camera = camera
        self.settings = settings

        self.locate = locate
        self.effects: list[ActiveEffect] = []
        self.quality = settings["vfx_quality"]

        presets = load_presets(self.config["emitters"])
        cap = self.config["particle_cap"][self.quality]
        self.world_particles = ParticleSystem(presets, cap, rng)
        self.screen_particles = ParticleSystem(presets, cap, rng)

        bus.subscribe(self.on_event)

    @property
    def is_reduced_motion(self) -> bool:
        return bool(self.settings["reduced_motion"])

    def on_event(self, event: GameEvent) -> None:
        spec = CATALOGUE.get(event.kind)
        if spec is None:
            return

        self.end_effects(spec.ends, event.racer_id)
        position = None
        if spec.burst is not None or spec.trauma:
            position = self.locate(event) if self.locate is not None else None

        self.start_effects(spec, event, position)

    def start_effects(self, spec: Spec, event: GameEvent, position) -> None:
        if spec.burst is not None and position is not None:
            heading = event.payload.get("heading", 0.0) + 180.0
            self.world_particles.emit(spec.burst, position[0], position[1], heading)

        if spec.effect is not None:
            self.add_effect(spec, event, position)

        if spec.line is not None:
            self.show_line(event_line_text(spec.line, event), event)
        if spec.trauma and not self.is_reduced_motion and self.is_on_screen(position):
            self.camera.add_trauma(self.config["screen"]["road_blocked_trauma"])

        if spec.flash and not self.is_reduced_motion:
            self.effects.append(ActiveEffect("flash", self.duration("flash", event), event))
        if spec.confetti:
            self.launch_confetti()

    def add_effect(self, spec: Spec, event: GameEvent, position) -> None:
        pulsing = spec.pulses and not self.is_reduced_motion
        effect = ActiveEffect(spec.effect, self.duration(spec.effect, event), event, position)

        effect.text = banner_text(event) if spec.effect == "lap_banner" else ""
        effect.is_pulsing = pulsing
        self.effects.append(effect)

    def duration(self, name: str, event: GameEvent) -> float | None:
        # Oil and speed limits may carry their own duration from the event script.
        if "duration" in event.payload and name in ROAD_EFFECTS:
            return event.payload["duration"]

        return self.config["durations"].get(name)

    def show_line(self, text: str, event: GameEvent) -> None:
        self.end_effects(("event_line",), None)

        line = ActiveEffect("event_line", self.duration("event_line", event), event, text=text)
        self.effects.append(line)

    def end_effects(self, names: tuple[str, ...], racer_id: int | None) -> None:
        kept = []
        for effect in self.effects:
            same_racer = racer_id is None or effect.event.racer_id == racer_id
            if effect.name in names and same_racer:
                continue

            kept.append(effect)

        self.effects = kept

    def is_on_screen(self, position) -> bool:
        if position is None or self.camera is None:
            return False

        x, y = self.camera.world_to_screen(*position)
        return 0 <= x <= self.camera.width and 0 <= y <= self.camera.height

    def launch_confetti(self) -> None:
        if self.camera is None:
            return

        for name in ("confetti_accent", "confetti_neutral"):
            for fraction in (0.25, 0.5, 0.75):
                x = self.camera.width * fraction
                self.screen_particles.emit(name, x, self.camera.height, heading=-90.0)

    def update(self, dt: float) -> None:
        if self.settings["vfx_quality"] != self.quality:
            self.quality = self.settings["vfx_quality"]
            self.world_particles.set_cap(self.config["particle_cap"][self.quality])
            self.screen_particles.set_cap(self.config["particle_cap"][self.quality])

        self.world_particles.update(dt)
        self.screen_particles.update(dt)
        self.age_effects(dt)

    def age_effects(self, dt: float) -> None:
        running = []
        for effect in self.effects:
            effect.elapsed += dt

            if effect.duration is None or effect.elapsed < effect.duration:
                running.append(effect)

        self.effects = running

    def active(self, name: str) -> list[ActiveEffect]:
        found = []
        for effect in self.effects:
            if effect.name == name:
                found.append(effect)

        return found

    def road_effects(self) -> list[ActiveEffect]:
        found = []
        for effect in self.effects:
            if effect.name in ROAD_EFFECTS:
                found.append(effect)

        return found

    def hatch_fractions(self) -> dict[int, float]:
        """Share of each wiping road's hatch on show; reduced motion skips the wipe."""
        fractions: dict[int, float] = {}
        if self.is_reduced_motion:
            return fractions

        for effect in self.effects:
            if effect.name == "hatch_wipe_in":
                fractions[effect.event.payload["edge_id"]] = effect.progress
            elif effect.name == "hatch_wipe_out":
                fractions[effect.event.payload["edge_id"]] = 1.0 - effect.progress

        return fractions

    def draw_world(self, surface: pygame.Surface, camera: Camera) -> None:
        self.world_particles.draw(surface, self.theme, camera.world_to_screen, camera.zoom)

    def draw_screen(self, surface: pygame.Surface) -> None:
        for effect in self.effects:
            draw_screen_effect(surface, self.theme, self.config["screen"], effect)

        self.screen_particles.draw(surface, self.theme, None, 1.0)


def event_line_text(base: str, event: GameEvent) -> str:
    text = event.payload.get("label", base)

    if "time_cost" in event.payload:
        text = f"{text}  +{event.payload['time_cost']:.1f}s"

    return text.upper()


def banner_text(event: GameEvent) -> str:
    if "lap" in event.payload and "laps" in event.payload:
        return f"LAP {event.payload['lap']}/{event.payload['laps']}"

    return "LAP"
