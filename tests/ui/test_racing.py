import pygame
import pytest

from srace.engine.bus import GameEventType
from srace.ui.app import App
from srace.ui.scenes.main_menu import MainMenuScene
from srace.ui.scenes.racing import RacingScene, track_file
from tests.ui.conftest import TINY_TRACK


@pytest.fixture
def app(ui_config):
    application = App(ui_config)
    application.register("racing", RacingScene)
    application.push(MainMenuScene(application))

    yield application
    pygame.quit()


def press(scene: RacingScene, key: int) -> None:
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key, unicode=""))


def open_tiny(app: App, **options) -> RacingScene:
    app.open_screen("racing", circuit=str(TINY_TRACK), **options)
    return app.scene


def past_countdown(app: App) -> None:
    seconds = app.config["racing"]["countdown_seconds"]
    for _ in range(round(seconds * 60) + 2):
        app.frame(1 / 60)


def test_circuit_found_by_file_name_display_name_or_path():
    assert track_file("harbor").name == "circuit_harbor.json"
    assert track_file("Harbor Loop").name == "circuit_harbor.json"
    assert track_file(str(TINY_TRACK)) == TINY_TRACK

    with pytest.raises(FileNotFoundError):
        track_file("nowhere")


def test_quick_race_options_open_the_racing_screen(app):
    scene = open_tiny(app, laps=1, preset="speed", seed=3)

    assert isinstance(scene, RacingScene)
    assert scene.track.laps == 1 and scene.player.preset == "speed"


def test_countdown_holds_the_race_then_it_runs(app):
    scene = open_tiny(app)
    app.frame(1 / 60)
    assert scene.engine.time == 0.0

    past_countdown(app)
    assert scene.engine.time > 0.0


def test_pause_freezes_the_race_and_escape_resumes(app):
    scene = open_tiny(app)
    past_countdown(app)

    press(scene, pygame.K_ESCAPE)
    frozen_at = scene.engine.time
    for _ in range(20):
        app.frame(1 / 60)
    assert scene.engine.time == frozen_at

    press(scene, pygame.K_ESCAPE)
    app.frame(1 / 30)
    assert scene.engine.time > frozen_at


def test_keys_reach_the_engine_and_the_player_driver(app):
    scene = open_tiny(app)
    past_countdown(app)
    events = []
    scene.bus.subscribe(events.append)

    press(scene, pygame.K_SPACE)
    press(scene, pygame.K_p)
    assert GameEventType.NITRO_START in [event.kind for event in events]
    assert scene.player.preset != "balanced"

    press(scene, pygame.K_TAB)
    assert scene.panel == "planner" and len(scene.panel_data) == len(scene.book.presets)
    press(scene, pygame.K_k)
    assert scene.panel == "top_k"
    app.frame(1 / 60)


def test_exit_arrow_key_and_click_queue_a_choice(app):
    scene = open_tiny(app)
    past_countdown(app)
    assert len(scene.arrows) > 1

    press(scene, pygame.K_2)
    assert scene.player.chosen_exit == scene.arrows[1].edge_id

    tip = scene.arrows[0].tip
    click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(round(tip[0]), round(tip[1])))
    scene.handle_event(click)
    assert scene.player.chosen_exit == scene.arrows[0].edge_id


def test_both_themes_draw_every_overlay(app):
    scene = open_tiny(app)
    past_countdown(app)

    for _ in range(2):
        press(scene, pygame.K_TAB)
        app.frame(1 / 60)
        press(scene, pygame.K_k)
        app.frame(1 / 60)
        press(scene, pygame.K_t)
        app.frame(1 / 60)

    assert app.theme.name == "dark"


def test_finished_race_shows_results_and_hands_them_back(app):
    received = []
    scene = open_tiny(app, laps=1, on_finish=received.append)
    past_countdown(app)

    while not scene.engine.is_finished:
        scene.step(1 / 60)
    app.frame(1 / 60)

    press(scene, pygame.K_RETURN)
    assert len(received) == 1 and len(received[0]) == 4
    assert app.scene is not scene


def test_restart_from_the_pause_menu_starts_a_fresh_race(app):
    scene = open_tiny(app)
    past_countdown(app)
    first_engine = scene.engine

    press(scene, pygame.K_ESCAPE)
    scene.restart()

    assert scene.engine is not first_engine and scene.engine.time == 0.0
    assert not scene.is_paused


CUSTOM_WEIGHTS = {"distance": 1.0, "time": 0.0, "fuel": 0.0, "risk": 0.0, "obstacle": 0.0}


def test_custom_weights_start_the_race_and_join_the_preset_cycle(app):
    scene = open_tiny(app, preset="custom", custom_weights=CUSTOM_WEIGHTS)
    assert scene.player.model.name == "custom"

    names = scene.player.preset_names()
    for _ in names:
        press(scene, pygame.K_p)

    assert scene.player.preset == "custom"
    assert scene.player.model.weights.distance == 1.0


def test_pickup_panel_shows_the_plan_and_f_follows_it(app):
    scene = open_tiny(app)
    past_countdown(app)

    press(scene, pygame.K_g)
    assert scene.panel == "pickups" and scene.panel_data.is_feasible
    app.frame(1 / 60)

    press(scene, pygame.K_f)
    assert scene.panel is None
    assert scene.player.route == scene.panel_data.route_edges


def test_f_plans_again_from_where_the_car_is_now(app):
    scene = open_tiny(app)
    past_countdown(app)

    press(scene, pygame.K_g)
    first_edge = scene.panel_data.route_edges[0]
    while scene.player_racer().edge_id == first_edge:
        app.frame(1 / 60)

    press(scene, pygame.K_f)
    assert scene.player.route[0] == scene.player_racer().edge_id
