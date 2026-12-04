import random
import statistics
import time

import pygame
import pytest

from srace.fx.particles import ParticleSystem, load_presets
from srace.fx.vfx import load_vfx_config
from srace.ui.theme import Theme, load_ui_config


@pytest.fixture
def config() -> dict:
    return load_vfx_config()


def make_system(config: dict, quality: str, seed: int = 1) -> ParticleSystem:
    cap = config["particle_cap"][quality]
    return ParticleSystem(load_presets(config["emitters"]), cap, random.Random(seed))


@pytest.mark.parametrize("quality", ["high", "low"])
def test_cap_is_never_exceeded(config, quality):
    system = make_system(config, quality)

    for _ in range(200):
        system.emit("sparks", 0, 0)

    assert system.alive == config["particle_cap"][quality]


def test_particles_expire_after_lifetime(config):
    system = make_system(config, "high")
    system.emit("pickup", 10, 10)
    assert system.alive == config["emitters"]["pickup"]["burst"]

    for _ in range(30):
        system.update(1 / 60)

    assert system.alive == 0


def test_same_seed_gives_same_particles(config):
    first = make_system(config, "high", seed=4)
    second = make_system(config, "high", seed=4)

    for system in (first, second):
        system.emit("nitro", 5, 5, heading=90)
        system.update(0.1)

    assert first.x[: first.alive] == second.x[: second.alive]


def test_lowering_cap_keeps_live_particles(config):
    system = make_system(config, "high")
    system.emit("confetti_neutral", 0, 0)

    system.set_cap(10)

    assert system.alive == 10
    system.update(0.01)


def test_full_cap_update_and_draw_fit_a_frame(config):
    pygame.init()
    surface = pygame.display.set_mode((1280, 720))
    theme = Theme("dark", load_ui_config())
    system = make_system(config, "high")

    for _ in range(100):
        system.emit("confetti_accent", 640, 360)

    # One warm-up frame, then the median frame, so one stall on a busy machine does not fail it.
    system.update(1 / 60)
    system.draw(surface, theme, None, 1.0)

    frame_times = []
    for _ in range(10):
        start = time.perf_counter()
        system.update(1 / 60)
        system.draw(surface, theme, None, 1.0)
        frame_times.append(time.perf_counter() - start)

    per_frame = statistics.median(frame_times)

    assert system.alive == 1500
    assert per_frame < 1 / 60
    pygame.quit()
