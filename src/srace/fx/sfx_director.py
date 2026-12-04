"""SFXDirector: turns bus events and Lab steps into sounds, using the tables in config/sfx.json.
It only listens and plays; it never changes game state."""

from collections.abc import Callable
from typing import Any

from srace.engine.bus import EventBus, GameEvent, GameEventType
from srace.fx.audio import Stereo, stereo_volumes

# Returns (screen_x, screen_width, distance_from_camera) for a racer, or None if unknown.
Locator = Callable[[int], tuple[float, float, float] | None]

PLAYER_CLEARS_FUEL_LOW = {
    GameEventType.REFUEL_END,
    GameEventType.OUT_OF_FUEL,
    GameEventType.DNF,
    GameEventType.RACER_FINISHED,
}


class SFXDirector:
    def __init__(
        self, bus: EventBus, sounds: Any, player_id: int = 0, locate: Locator | None = None
    ) -> None:
        self.sounds = sounds
        self.config = sounds.config
        self.player_id = player_id
        self.locate = locate
        self.fuel_low_timer: float | None = None

        bus.subscribe(self.on_event)

    def stereo_for(self, racer_id: int | None) -> Stereo:
        if racer_id is None or racer_id == self.player_id or self.locate is None:
            return 1.0, 1.0

        place = self.locate(racer_id)
        if place is None:
            return 1.0, 1.0

        silence = self.config["panning"]["silence_distance"]
        return stereo_volumes(place[0], place[1], place[2], silence)

    def on_event(self, event: GameEvent) -> None:
        is_player = event.racer_id == self.player_id
        stereo = self.stereo_for(event.racer_id)

        if is_player and event.kind in PLAYER_CLEARS_FUEL_LOW:
            self.fuel_low_timer = None

        if event.kind == GameEventType.FUEL_LOW:
            self.start_fuel_low(is_player)
        elif event.kind == GameEventType.CHECKPOINT_PASSED:
            self.sounds.play("checkpoint", self.checkpoint_variant(event.payload), stereo)
        elif event.kind == GameEventType.RACER_FINISHED:
            self.cheer_if_podium(event, is_player)
        else:
            self.play_mapped(event, stereo)

        self.update_loops(event, stereo)

    def play_mapped(self, event: GameEvent, stereo: Stereo) -> None:
        for sound_key in self.config["events"].get(event.kind.value, []):
            self.sounds.play(sound_key, None, stereo)

    def update_loops(self, event: GameEvent, stereo: Stereo) -> None:
        racer = event.racer_id

        if event.kind == GameEventType.NITRO_START:
            self.sounds.start_loop(("turbo", racer), "turbo_whine", stereo)
        if event.kind == GameEventType.REFUEL_START:
            self.sounds.start_loop(("pour", racer), "refuel_pour", stereo)

        if event.kind in (GameEventType.NITRO_END, GameEventType.DNF):
            self.sounds.stop_loop(("turbo", racer))
        if event.kind in (GameEventType.REFUEL_END, GameEventType.DNF):
            self.sounds.stop_loop(("pour", racer))

    def checkpoint_variant(self, payload: dict[str, Any]) -> int:
        """Pitch rises through the lap: the lap's checkpoints are split into equal pitch steps."""
        variants = len(self.config["sounds"]["checkpoint"]["files"])
        index = payload.get("index", 0)
        count = payload.get("count")

        if not count:
            return index % variants

        return min(variants - 1, index * variants // count)

    def cheer_if_podium(self, event: GameEvent, is_player: bool) -> None:
        position = event.payload.get("position")

        if is_player and position is not None and position <= self.config["cheer_top_positions"]:
            self.sounds.play("crowd_cheer")

    def start_fuel_low(self, is_player: bool) -> None:
        if not is_player or self.fuel_low_timer is not None:
            return

        self.sounds.play("fuel_low")
        self.fuel_low_timer = self.config["fuel_low_repeat"]

    def update(self, dt: float) -> None:
        """Repeats the player's low-fuel beep until a refuel or the end of their race."""
        if self.fuel_low_timer is None:
            return

        self.fuel_low_timer -= dt
        if self.fuel_low_timer <= 0:
            self.sounds.play("fuel_low")
            self.fuel_low_timer += self.config["fuel_low_repeat"]

    def lab_step(self, step_kind: str, progress: float) -> None:
        """Algorithm Lab tick; progress from 0 to 1 raises the pitch in three steps."""
        sound_key = self.config["lab_steps"].get(step_kind)
        if sound_key is None:
            return

        variants = len(self.config["sounds"][sound_key]["files"])
        variant = min(variants - 1, int(progress * variants))
        self.sounds.play(sound_key, variant)

    def countdown_beep(self, is_go: bool) -> None:
        self.sounds.play("countdown_high" if is_go else "countdown_low")
