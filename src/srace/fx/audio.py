"""SoundManager: mixer setup, channel groups, volume buses, cooldowns, panning and ducking.
Turns into a silent no-op when no audio device can be opened."""

import json
import math
import random
from pathlib import Path
from typing import Any

import pygame

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CONFIG_PATH = ROOT / "config" / "sfx.json"
ASSETS_DIR = ROOT / "assets"

Stereo = tuple[float, float]


def load_sfx_config(path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def stereo_volumes(
    screen_x: float, screen_width: float, distance: float, silence_distance: float
) -> Stereo:
    """Left/right gains: pan from screen x, fade to silence with distance from the camera."""
    fade = max(0.0, 1.0 - distance / silence_distance)
    position = min(1.0, max(0.0, screen_x / screen_width))

    left = fade * min(1.0, 2.0 * (1.0 - position))
    right = fade * min(1.0, 2.0 * position)

    return left, right


def move_toward(value: float, target: float, step: float) -> float:
    if value < target:
        return min(target, value + step)

    return max(target, value - step)


class SoundManager:
    def __init__(
        self, config: dict[str, Any], rng: random.Random, assets_dir: Path = ASSETS_DIR
    ) -> None:
        self.config = config
        self.rng = rng
        self.assets_dir = assets_dir
        self.volumes = dict(config["volumes"])

        self.clock = 0.0
        self.last_played: dict[str, float] = {}
        self.channel_owner: dict[int, str] = {}
        self.loops: dict[Any, pygame.mixer.Channel] = {}

        self.duck_gain = 1.0
        self.duck_hold = 0.0
        self.current_music: str | None = None
        self.pending_music: str | None = None

        self.sounds: dict[str, pygame.mixer.Sound] = {}
        self.is_enabled = self.start_mixer()
        if self.is_enabled:
            self.load_sounds()

    def start_mixer(self) -> bool:
        settings = self.config["mixer"]

        try:
            pygame.mixer.pre_init(
                settings["frequency"], settings["size"], settings["channels"], settings["buffer"]
            )
            pygame.mixer.init()
            pygame.mixer.set_num_channels(settings["num_channels"])
            pygame.mixer.set_reserved(settings["num_channels"])
        except pygame.error:
            return False

        return True

    def load_sounds(self) -> None:
        for spec in self.config["sounds"].values():
            for stem in spec["files"]:
                self.sounds[stem] = pygame.mixer.Sound(self.sfx_path(stem))

        for stem in self.config["engine"]["loops"]:
            self.sounds[stem] = pygame.mixer.Sound(self.sfx_path(stem))

    def sfx_path(self, stem: str) -> Path:
        return self.assets_dir / "sfx" / f"{stem}.wav"

    def bus_gain(self, group: str) -> float:
        bus = self.config["group_bus"][group]
        return self.volumes["master"] * self.volumes[bus]

    def set_volume(self, bus: str, value: float) -> None:
        self.volumes[bus] = min(1.0, max(0.0, value))
        self.apply_music_volume()

    def group_channels(self, group: str) -> range:
        first, last = self.config["groups"][group]
        return range(first, last + 1)

    def playing_count(self, sound_key: str, group: str) -> int:
        count = 0

        for index in self.group_channels(group):
            is_busy = pygame.mixer.Channel(index).get_busy()
            if is_busy and self.channel_owner.get(index) == sound_key:
                count += 1

        return count

    def free_channel(self, group: str) -> int | None:
        for index in self.group_channels(group):
            if not pygame.mixer.Channel(index).get_busy():
                return index

        return None

    def is_allowed(self, sound_key: str, spec: dict[str, Any]) -> bool:
        since_last = self.clock - self.last_played.get(sound_key, -math.inf)
        if since_last < spec["cooldown"]:
            return False

        return self.playing_count(sound_key, spec["group"]) < spec["max_instances"]

    def pick_file(self, files: list[str], variant: int | None) -> str:
        if variant is None:
            return self.rng.choice(files)

        return files[min(max(variant, 0), len(files) - 1)]

    def play(
        self,
        sound_key: str,
        variant: int | None = None,
        stereo: Stereo = (1.0, 1.0),
        loops: int = 0,
    ) -> pygame.mixer.Channel | None:
        """Play one catalogue sound if its cooldown, instance cap and group allow it."""
        if not self.is_enabled:
            return None

        spec = self.config["sounds"][sound_key]
        index = self.free_channel(spec["group"])
        if index is None or not self.is_allowed(sound_key, spec):
            return None

        sound = self.sounds[self.pick_file(spec["files"], variant)]
        jitter = self.config["volume_jitter"]
        gain = (
            spec["volume"] * self.bus_gain(spec["group"]) * self.rng.uniform(1 - jitter, 1 + jitter)
        )

        channel = pygame.mixer.Channel(index)
        channel.play(sound, loops=loops)
        channel.set_volume(min(1.0, gain * stereo[0]), min(1.0, gain * stereo[1]))

        self.channel_owner[index] = sound_key
        self.last_played[sound_key] = self.clock
        if spec["ducks_music"]:
            self.duck(sound.get_length())

        return channel

    def start_loop(self, loop_key: Any, sound_key: str, stereo: Stereo = (1.0, 1.0)) -> None:
        self.stop_loop(loop_key)

        channel = self.play(sound_key, 0, stereo, loops=-1)
        if channel is not None:
            self.loops[loop_key] = channel

    def stop_loop(self, loop_key: Any) -> None:
        channel = self.loops.pop(loop_key, None)

        if channel is not None:
            channel.stop()

    def duck(self, seconds: float) -> None:
        self.duck_hold = max(self.duck_hold, seconds)

    def update_ducking(self, dt: float) -> None:
        ducking = self.config["ducking"]
        level = ducking["level"]
        self.duck_hold = max(0.0, self.duck_hold - dt)

        if self.duck_hold > 0:
            step = (1.0 - level) * dt / ducking["attack"]
            self.duck_gain = move_toward(self.duck_gain, level, step)
        else:
            step = (1.0 - level) * dt / ducking["release"]
            self.duck_gain = move_toward(self.duck_gain, 1.0, step)

    def play_music(self, name: str) -> None:
        """Cross-fade to a music loop: fade the old one out, then fade the new one in."""
        if not self.is_enabled or name == self.current_music:
            return

        self.pending_music = name
        self.current_music = name

        if pygame.mixer.music.get_busy():
            pygame.mixer.music.fadeout(self.half_crossfade_ms())
        else:
            self.start_pending_music()

    def half_crossfade_ms(self) -> int:
        return int(self.config["music"]["crossfade"] * 1000 / 2)

    def start_pending_music(self) -> None:
        track = self.config["music"]["tracks"][self.pending_music]
        self.pending_music = None

        pygame.mixer.music.load(self.assets_dir / "music" / f"{track}.wav")
        pygame.mixer.music.play(loops=-1, fade_ms=self.half_crossfade_ms())
        self.apply_music_volume()

    def apply_music_volume(self) -> None:
        if self.is_enabled:
            music_gain = self.volumes["master"] * self.volumes["music"] * self.duck_gain
            pygame.mixer.music.set_volume(music_gain)

    def update(self, dt: float) -> None:
        self.clock += dt
        self.update_ducking(dt)

        if not self.is_enabled:
            return

        if self.pending_music is not None and not pygame.mixer.music.get_busy():
            self.start_pending_music()

        self.apply_music_volume()
