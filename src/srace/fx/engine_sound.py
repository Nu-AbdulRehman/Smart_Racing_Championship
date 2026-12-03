"""Engine loops per car, picked by speed band, on the reserved engine channels.
The player's engine is louder than the opponents'; volumes come from config/sfx.json."""

import pygame

from srace.fx.audio import SoundManager, Stereo


def speed_band(speed_fraction: float, band_count: int) -> int:
    clamped = min(1.0, max(0.0, speed_fraction))
    return round(clamped * (band_count - 1))


class EngineSounds:
    def __init__(self, manager: SoundManager) -> None:
        self.manager = manager
        self.settings = manager.config["engine"]
        self.channels = list(manager.group_channels("engine"))
        self.current_band: dict[int, int] = {}

    def update_car(
        self, slot: int, speed_fraction: float, is_player: bool, stereo: Stereo = (1.0, 1.0)
    ) -> None:
        """Call once per frame per car; slot is 0 to 3."""
        if not self.manager.is_enabled:
            return

        loops = self.settings["loops"]
        band = speed_band(speed_fraction, len(loops))
        channel = pygame.mixer.Channel(self.channels[slot])

        # ponytail: one channel per car, so a band change swaps loops with a short fade
        # instead of mixing two loops; give each car two channels if the step is audible.
        if self.current_band.get(slot) != band:
            sound = self.manager.sounds[loops[band]]
            channel.play(sound, loops=-1, fade_ms=self.settings["band_fade_ms"])
            self.current_band[slot] = band

        base = self.settings["player_volume"] if is_player else self.settings["opponent_volume"]
        gain = base * self.manager.bus_gain("engine")
        channel.set_volume(gain * stereo[0], gain * stereo[1])

    def stop_all(self) -> None:
        if not self.manager.is_enabled:
            return

        for index in self.channels:
            pygame.mixer.Channel(index).stop()

        self.current_band.clear()
