import pygame
import pytest

from srace.ui.app import App
from srace.ui.explorer.effects import route_part
from srace.ui.scenes.main_menu import MainMenuScene
from srace.ui.scenes.track_explorer import TrackExplorerScene
from srace.ui.track_paint import edge_points
from srace.ui.track_renderer import midpoint

HARBOR_PIER_ROAD = 23
HARBOR_PIER = 20


@pytest.fixture
def app(ui_config):
    application = App(ui_config)
    application.register("track_explorer", TrackExplorerScene)
    application.push(MainMenuScene(application))

    yield application
    pygame.quit()


def open_explorer(app: App, circuit: str) -> TrackExplorerScene:
    app.open_screen("track_explorer", circuit=circuit, laps=3, preset="balanced", seed=7)
    app.frame(1 / 60)

    return app.scene


def event_lines(scene: TrackExplorerScene) -> list[str]:
    texts = []
    for effect in scene.effects.vfx.active("event_line"):
        texts.append(effect.text)

    return texts


def close_pier_road(app: App, scene: TrackExplorerScene) -> None:
    road = scene.state.graph.edges[HARBOR_PIER_ROAD]
    middle = scene.camera.world_to_screen(*midpoint(edge_points(scene.state.graph, road)))

    scene.toggle_road_at((round(middle[0]), round(middle[1])))
    app.frame(1 / 60)


def test_route_part_grows_from_the_start():
    edges = [4, 5, 6, 7]

    assert route_part(edges, 0.0) == []
    assert route_part(edges, 0.3) == [4, 5]
    assert route_part(edges, 1.0) == edges


def test_a_new_target_redraws_the_route_from_the_source(app):
    scene = open_explorer(app, "harbor")
    assert scene.state.target != HARBOR_PIER
    assert scene.effects.redraw_fraction() == 1.0

    pier = scene.state.graph.vertices[HARBOR_PIER]
    x, y = scene.camera.world_to_screen(pier.x, pier.y)
    scene.pick((round(x), round(y)), is_source=False)
    app.frame(1 / 60)

    assert 0.0 < scene.effects.redraw_fraction() < 1.0
    assert "ROUTE TO V20" in event_lines(scene)

    for _ in range(60):
        app.frame(1 / 60)
    assert scene.effects.redraw_fraction() == 1.0


def test_reduced_motion_draws_the_whole_route_at_once(app):
    app.settings["reduced_motion"] = True
    scene = open_explorer(app, "harbor")

    scene.effects.route_changed([], scene.state.selected_path(), "Reroute")
    app.frame(1 / 60)

    assert scene.effects.redraw_fraction() == 1.0


def test_closing_and_reopening_a_road_publish_road_events(app):
    scene = open_explorer(app, "harbor")
    scene.state.select_target(HARBOR_PIER)

    close_pier_road(app, scene)
    assert event_lines(scene) == ["ROAD CLOSED"]
    assert scene.effects.vfx.active("hatch_wipe_in")

    close_pier_road(app, scene)
    assert event_lines(scene) == ["ROAD CLEARED"]
    assert scene.effects.vfx.active("hatch_wipe_out")


def test_a_preset_that_changes_the_route_announces_a_reroute(app):
    scene = open_explorer(app, "city")
    has_rerouted = False

    for _ in scene.state.preset_names:
        before = scene.state.selected_path()
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p))
        app.frame(1 / 60)

        if scene.state.selected_path() != before:
            assert scene.effects.vfx.active("route_redraw")
            assert f"{scene.state.preset.upper()} ROUTE" in event_lines(scene)
            has_rerouted = True

    assert has_rerouted


def advance(app: App, frames: int) -> None:
    for _ in range(frames):
        app.frame(1 / 60)


def test_closing_a_road_wipes_the_hatch_in_then_out(app):
    scene = open_explorer(app, "harbor")

    close_pier_road(app, scene)
    advance(app, 5)
    assert 0.0 < scene.effects.vfx.hatch_fractions()[HARBOR_PIER_ROAD] < 1.0

    advance(app, 60)
    assert scene.effects.vfx.hatch_fractions() == {}

    close_pier_road(app, scene)
    advance(app, 5)
    assert 0.0 < scene.effects.vfx.hatch_fractions()[HARBOR_PIER_ROAD] < 1.0


def test_reduced_motion_shows_the_whole_hatch_at_once(app):
    app.settings["reduced_motion"] = True
    scene = open_explorer(app, "harbor")

    close_pier_road(app, scene)

    assert scene.effects.vfx.hatch_fractions() == {}
    assert scene.effects.redraw_fraction() == 1.0


def test_a_reroute_keeps_the_old_route_to_fade_out(app):
    scene = open_explorer(app, "harbor")
    before = scene.state.selected_path()

    scene.effects.route_changed(before, [], "Reroute")
    app.frame(1 / 60)

    assert scene.effects.old_route == before
    assert scene.effects.redraw_fraction() < 1.0
