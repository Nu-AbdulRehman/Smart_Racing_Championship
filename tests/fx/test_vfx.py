import random

import pygame
import pytest

from srace.engine.bus import EventBus, GameEvent, GameEventType
from srace.fx.vfx import CATALOGUE, ROAD_EFFECTS, VFXDirector
from srace.ui.camera import Camera
from srace.ui.theme import Theme, load_ui_config


@pytest.fixture
def setup():
    pygame.init()
    surface = pygame.display.set_mode((640, 360))
    ui_config = load_ui_config()

    settings = dict(ui_config["settings_defaults"])
    camera = Camera(ui_config["camera"], (640, 360))
    bus = EventBus()

    director = VFXDirector(
        bus, Theme("dark", ui_config), camera, settings, random.Random(3), lambda event: (0.0, 0.0)
    )
    yield bus, director, camera, settings, surface
    pygame.quit()


def publish(bus: EventBus, kind: GameEventType, **payload) -> None:
    bus.publish(GameEvent(kind, 0.0, racer_id=1, payload=payload))


@pytest.mark.parametrize("kind", [kind for kind in CATALOGUE if kind != GameEventType.REFUEL_END])
def test_every_catalogue_event_triggers_an_effect(setup, kind):
    bus, director, _, _, surface = setup
    particles_before = director.world_particles.alive

    publish(bus, kind)

    has_particles = director.world_particles.alive > particles_before
    assert director.effects or has_particles
    director.update(1 / 60)
    director.draw_screen(surface)


def test_refuel_end_clears_refuel_and_fuel_low(setup):
    bus, director, _, _, _ = setup
    publish(bus, GameEventType.FUEL_LOW)
    publish(bus, GameEventType.REFUEL_START)

    publish(bus, GameEventType.REFUEL_END)

    assert director.active("refuel") == []
    assert director.active("fuel_low") == []


def test_road_blocked_shakes_camera_and_shows_event_line(setup):
    bus, director, camera, _, _ = setup

    publish(bus, GameEventType.ROAD_BLOCKED, edge_id=4)

    assert camera.trauma == pytest.approx(0.15)
    assert director.active("event_line")[0].text == "ROAD CLOSED"
    assert director.road_effects()[0].name == "hatch_wipe_in"


def test_reduced_motion_has_no_shake_flash_or_pulse(setup):
    bus, director, camera, settings, _ = setup
    settings["reduced_motion"] = True

    publish(bus, GameEventType.ROAD_BLOCKED)
    publish(bus, GameEventType.LAP_COMPLETE, lap=2, laps=3)
    publish(bus, GameEventType.SPEED_RESTRICTION)

    assert camera.trauma == 0
    assert director.active("flash") == []
    assert not director.active("speed_limit")[0].is_pulsing
    assert director.active("lap_banner")[0].text == "LAP 2/3"


def test_effects_expire_and_new_event_line_replaces_old(setup):
    bus, director, _, _, _ = setup
    publish(bus, GameEventType.OIL_SPILL, duration=2.0)
    publish(bus, GameEventType.REROUTE, time_cost=2.4)

    lines = director.active("event_line")
    assert len(lines) == 1 and lines[0].text == "REROUTE  +2.4S"

    director.update(2.5)
    assert director.active("oil") == []
    assert ROAD_EFFECTS


def test_quality_change_lowers_cap(setup):
    _, director, _, settings, _ = setup
    settings["vfx_quality"] = "low"

    director.update(0.0)

    assert director.world_particles.cap == director.config["particle_cap"]["low"]


def test_champion_confetti_and_world_draw(setup):
    bus, director, camera, _, surface = setup

    publish(bus, GameEventType.CHAMPION)
    publish(bus, GameEventType.NITRO_START, heading=45)
    director.update(0.1)

    assert director.screen_particles.alive > 0
    director.draw_world(surface, camera)
    director.draw_screen(surface)
