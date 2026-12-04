import random

import pygame
import pytest

from srace.fx import audio
from srace.fx.audio import SoundManager, load_sfx_config, stereo_volumes
from srace.fx.engine_sound import EngineSounds, speed_band


@pytest.fixture
def manager():
    sounds = SoundManager(load_sfx_config(), random.Random(1))
    yield sounds

    pygame.mixer.quit()


def test_every_catalogue_sound_has_a_file():
    config = load_sfx_config()
    stems = list(config["engine"]["loops"])

    for spec in config["sounds"].values():
        stems.extend(spec["files"])

    for stem in stems:
        assert (audio.ASSETS_DIR / "sfx" / f"{stem}.wav").exists(), stem

    for track in config["music"]["tracks"].values():
        assert (audio.ASSETS_DIR / "music" / f"{track}.wav").exists(), track


def test_every_mapped_event_uses_a_known_sound():
    config = load_sfx_config()

    for sound_keys in config["events"].values():
        for sound_key in sound_keys:
            assert sound_key in config["sounds"]

    for sound_key in config["lab_steps"].values():
        assert sound_key in config["sounds"]


def test_channel_groups_cover_all_channels_once():
    config = load_sfx_config()
    used = []

    for first, last in config["groups"].values():
        used.extend(range(first, last + 1))

    assert sorted(used) == list(range(config["mixer"]["num_channels"]))


def test_stereo_pans_and_fades_with_distance():
    assert stereo_volumes(640, 1280, 0, 900) == (1.0, 1.0)
    assert stereo_volumes(0, 1280, 0, 900) == (1.0, 0.0)
    assert stereo_volumes(1280, 1280, 0, 900) == (0.0, 1.0)
    assert stereo_volumes(640, 1280, 900, 900) == (0.0, 0.0)


def test_cooldown_blocks_quick_repeats(manager):
    assert manager.play("reroute") is not None
    assert manager.play("reroute") is None

    manager.update(0.6)
    pygame.mixer.stop()

    assert manager.play("reroute") is not None


def test_max_instances_caps_overlap(manager):
    played = 0

    for _ in range(5):
        if manager.play("checkpoint") is not None:
            played += 1

        manager.update(0.1)

    assert played == 3


def test_ducking_lowers_then_restores_music(manager):
    level = manager.config["ducking"]["level"]
    manager.duck(1.0)

    for _ in range(30):
        manager.update(0.02)

    assert manager.duck_gain == pytest.approx(level)

    for _ in range(100):
        manager.update(0.02)

    assert manager.duck_gain == pytest.approx(1.0)


def test_loops_start_and_stop(manager):
    manager.start_loop(("turbo", 1), "turbo_whine")
    assert ("turbo", 1) in manager.loops

    manager.stop_loop(("turbo", 1))
    assert ("turbo", 1) not in manager.loops


def test_music_starts(manager):
    manager.play_music("menu")
    manager.update(0.1)

    assert manager.current_music == "menu"


def test_falls_back_to_silence_without_audio_device(monkeypatch):
    def broken_init(*args, **kwargs):
        raise pygame.error("no audio device")

    monkeypatch.setattr(pygame.mixer, "init", broken_init)
    sounds = SoundManager(load_sfx_config(), random.Random(1))

    assert not sounds.is_enabled
    assert sounds.play("checkpoint") is None

    sounds.start_loop("x", "turbo_whine")
    sounds.play_music("race")
    sounds.update(0.1)
    EngineSounds(sounds).update_car(0, 0.5, True)


def test_speed_band_is_clamped():
    assert speed_band(-1.0, 6) == 0
    assert speed_band(0.5, 6) == 2
    assert speed_band(2.0, 6) == 5


def test_engine_loops_switch_band(manager):
    engines = EngineSounds(manager)

    engines.update_car(0, 0.0, True)
    engines.update_car(0, 1.0, True)

    assert engines.current_band[0] == 5

    engines.stop_all()
