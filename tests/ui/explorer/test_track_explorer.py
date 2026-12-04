import pygame
import pytest

from srace.core.graph import EdgeStatus
from srace.ui.app import App
from srace.ui.explorer.panels import band_title, panel_lines
from srace.ui.scenes.main_menu import MainMenuScene
from srace.ui.scenes.placeholder import PlaceholderScene
from srace.ui.scenes.quick_race import QuickRaceScene
from srace.ui.scenes.racing import RacingScene
from srace.ui.scenes.track_explorer import TrackExplorerScene
from srace.ui.track_paint import edge_points
from srace.ui.track_renderer import midpoint

CIRCUITS = ["harbor", "mountain", "city", "generated"]
HARBOR_PIER_ROAD = 23
HARBOR_PIER = 20


@pytest.fixture
def app(ui_config):
    application = App(ui_config)
    application.register("track_explorer", TrackExplorerScene)
    application.push(MainMenuScene(application))

    yield application
    pygame.quit()


def open_explorer(app: App, circuit: str, preset: str = "balanced") -> TrackExplorerScene:
    app.open_screen("track_explorer", circuit=circuit, laps=3, preset=preset, seed=7)
    app.frame(1 / 60)

    return app.scene


def screen_position(scene: TrackExplorerScene, vertex_id: int) -> tuple[int, int]:
    vertex = scene.state.graph.vertices[vertex_id]
    x, y = scene.camera.world_to_screen(vertex.x, vertex.y)

    return round(x) + scene.map_rect.x, round(y) + scene.map_rect.y


def post(app: App, event_type: int, **fields) -> None:
    pygame.event.post(pygame.event.Event(event_type, **fields))
    app.frame(1 / 60)


def click(app: App, scene: TrackExplorerScene, vertex_id: int, button: int) -> None:
    position = screen_position(scene, vertex_id)
    post(app, pygame.MOUSEBUTTONDOWN, pos=position, button=button)
    post(app, pygame.MOUSEBUTTONUP, pos=position, button=button)


def key(app: App, key_code: int) -> None:
    post(app, pygame.KEYDOWN, key=key_code)


def texts(scene: TrackExplorerScene) -> list[str]:
    lines = []
    for text, _token in panel_lines(scene.state, scene.config):
        lines.append(text)

    return lines


@pytest.mark.parametrize("circuit", CIRCUITS)
def test_clicks_pick_from_and_to_on_every_circuit(app, circuit):
    scene = open_explorer(app, circuit)
    source, target = scene.state.track.checkpoint_sequence[:2]

    click(app, scene, source, 1)
    click(app, scene, target, 3)

    assert scene.state.source == source
    assert scene.state.target == target
    assert f"FROM V{source}   TO V{target}" in texts(scene)
    assert scene.table.rows


def test_dragging_pans_without_picking(app):
    scene = open_explorer(app, "harbor")
    source = scene.state.source
    camera_x = scene.camera.x
    start = screen_position(scene, scene.state.track.checkpoint_sequence[3])

    post(app, pygame.MOUSEBUTTONDOWN, pos=start, button=1)
    post(app, pygame.MOUSEMOTION, pos=(start[0] + 40, start[1]), rel=(40, 0), buttons=(1, 0, 0))
    post(app, pygame.MOUSEBUTTONUP, pos=(start[0] + 40, start[1]), button=1)

    assert scene.state.source == source
    assert scene.camera.x != camera_x


def test_closing_a_road_warns_that_the_target_is_cut_off(app):
    scene = open_explorer(app, "harbor")
    click(app, scene, HARBOR_PIER, 3)

    road = scene.state.graph.edges[HARBOR_PIER_ROAD]
    middle = scene.camera.world_to_screen(*midpoint(edge_points(scene.state.graph, road)))
    scene.toggle_road_at((round(middle[0]), round(middle[1])))
    app.frame(1 / 60)

    assert road.status == EdgeStatus.BLOCKED
    assert "WARNING: V20 CANNOT BE REACHED FROM V0" in texts(scene)
    assert band_title(scene.state)[1] == "accent.text"


def test_sliders_change_the_custom_preset(app):
    scene = open_explorer(app, "city", preset="custom")
    before = scene.state.custom_weights.distance

    key(app, pygame.K_RIGHT)

    assert scene.state.custom_weights.distance == pytest.approx(before + 0.05)
    assert scene.state.option_for("custom") is not None


def test_p_cycles_the_preset_and_c_cycles_the_circuit(app):
    scene = open_explorer(app, "city")

    key(app, pygame.K_p)
    assert scene.state.preset == scene.state.preset_names[1]

    key(app, pygame.K_c)
    assert scene.circuit != "city"
    assert scene.state.preset == scene.state.preset_names[1]


def test_x_shows_the_rejected_candidate_with_reasons_and_back(app):
    scene = open_explorer(app, "harbor")

    key(app, pygame.K_x)
    assert scene.circuit == scene.config["rejected_track"]
    assert "VALIDATOR: CANDIDATE REJECTED" in texts(scene)

    key(app, pygame.K_RETURN)
    assert app.scene is scene

    key(app, pygame.K_x)
    assert scene.circuit == "harbor"


def test_enter_starts_the_race_with_the_explored_choices(app):
    scene = open_explorer(app, "mountain")
    key(app, pygame.K_p)

    key(app, pygame.K_RETURN)

    assert isinstance(app.scene, PlaceholderScene)
    assert app.scene.name == "racing"
    expected = {"circuit": "mountain", "laps": 3, "preset": scene.state.preset, "seed": 7}
    assert app.scene.options == expected


def test_custom_preset_race_carries_its_weights(app):
    scene = open_explorer(app, "city", preset="custom")
    key(app, pygame.K_RIGHT)

    key(app, pygame.K_RETURN)

    weights = app.scene.options["custom_weights"]
    assert app.scene.options["preset"] == "custom"
    assert weights["distance"] == pytest.approx(scene.state.custom_weights.distance)


def test_quick_race_explore_button_opens_the_explorer(app, monkeypatch):
    monkeypatch.setattr("srace.ui.scenes.quick_race.available_circuits", lambda: ["city", "harbor"])
    app.push(QuickRaceScene(app))

    for _ in range(4):
        key(app, pygame.K_DOWN)
    key(app, pygame.K_RETURN)

    assert isinstance(app.scene, TrackExplorerScene)
    assert app.scene.circuit == "city"

    key(app, pygame.K_ESCAPE)
    assert isinstance(app.scene, QuickRaceScene)


def test_resize_and_theme_switch_keep_drawing(app):
    scene = open_explorer(app, "city")

    post(app, pygame.VIDEORESIZE, size=(1000, 640), w=1000, h=640)
    key(app, pygame.K_t)

    config = scene.config
    assert scene.map_rect.size == (1000 - config["panel_width"], 640 - config["table_height"])
    assert scene.camera.width == scene.map_rect.width


def test_custom_preset_starts_a_real_race(app):
    app.register("racing", RacingScene)
    scene = open_explorer(app, "city", preset="custom")
    key(app, pygame.K_RIGHT)

    key(app, pygame.K_RETURN)

    assert isinstance(app.scene, RacingScene)
    assert app.scene.player.model.name == "custom"
    assert app.scene.player.model.weights == scene.state.custom_weights
