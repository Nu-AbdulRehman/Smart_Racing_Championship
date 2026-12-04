import json

import pygame
import pytest

from srace.ui import menu_data
from srace.ui.app import App
from srace.ui.scenes.instructions import InstructionsScene
from srace.ui.scenes.main_menu import MainMenuScene
from srace.ui.scenes.placeholder import PlaceholderScene
from srace.ui.scenes.quick_race import QuickRaceScene
from srace.ui.scenes.settings_menu import SettingsScene
from srace.ui.settings import load_settings


def key(app: App, key_code: int) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key_code))
    app.frame(1 / 60)


def choose_menu_item(app: App, index: int) -> None:
    for _ in range(index):
        key(app, pygame.K_DOWN)

    key(app, pygame.K_RETURN)


@pytest.fixture
def app(ui_config, tmp_path, monkeypatch):
    monkeypatch.setattr(
        "srace.ui.scenes.settings_menu.settings_path", lambda config: tmp_path / "settings.json"
    )
    application = App(ui_config)
    application.push(MainMenuScene(application))

    yield application
    pygame.quit()


EXPECTED = [
    (PlaceholderScene, "championship"),
    (QuickRaceScene, None),
    (PlaceholderScene, "algorithm_lab"),
    (PlaceholderScene, "generate_track"),
    (InstructionsScene, None),
    (SettingsScene, None),
]


@pytest.mark.parametrize("index", range(len(EXPECTED)))
def test_every_menu_path_reaches_its_screen_and_back(app, index):
    scene_type, name = EXPECTED[index]

    choose_menu_item(app, index)
    assert isinstance(app.scene, scene_type)
    if name is not None:
        assert app.scene.name == name

    key(app, pygame.K_ESCAPE)
    assert isinstance(app.scene, MainMenuScene)


def test_quit_item_stops_app(app):
    choose_menu_item(app, len(EXPECTED))

    assert not app.is_running


def test_registered_screen_replaces_placeholder(app):
    opened = []

    def factory(application, **options):
        opened.append(options)
        return InstructionsScene(application)

    app.register("championship", factory)
    choose_menu_item(app, 0)

    assert isinstance(app.scene, InstructionsScene)
    assert opened == [{"seed": app.settings["seed"]}]


def test_quick_race_start_passes_choices(app, monkeypatch):
    monkeypatch.setattr("srace.ui.scenes.quick_race.available_circuits", lambda: ["city", "harbor"])
    monkeypatch.setattr("srace.ui.scenes.quick_race.lap_choices", lambda: ["1", "2", "3"])
    monkeypatch.setattr("srace.ui.scenes.quick_race.preset_names", lambda: ["balanced", "speed"])
    app.push(QuickRaceScene(app))

    key(app, pygame.K_RIGHT)
    for _ in range(3):
        key(app, pygame.K_DOWN)
    key(app, pygame.K_RETURN)

    assert app.scene.name == "racing"
    assert app.scene.options == {"circuit": "harbor", "laps": 3, "preset": "balanced", "seed": 7}


def test_quick_race_without_data_does_not_start(app, monkeypatch):
    monkeypatch.setattr("srace.ui.scenes.quick_race.available_circuits", lambda: [])
    scene = QuickRaceScene(app)
    app.push(scene)

    scene.start()

    assert app.scene is scene


def test_settings_apply_and_save_on_leave(app, ui_config, tmp_path):
    choose_menu_item(app, 5)
    key(app, pygame.K_LEFT)

    for _ in range(4):
        key(app, pygame.K_DOWN)
    key(app, pygame.K_RIGHT)
    key(app, pygame.K_ESCAPE)

    saved = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert saved["master_volume"] == 0.9
    assert saved["theme"] == "light"
    assert app.theme.name == "light"


def test_load_settings_ignores_bad_values(ui_config, tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"seed": "seven", "theme": "light", "extra": 1}), encoding="utf-8")

    settings = load_settings(ui_config, path)

    assert settings["seed"] == ui_config["settings_defaults"]["seed"]
    assert settings["theme"] == "light"
    assert "extra" not in settings


def test_load_settings_survives_broken_file(ui_config, tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")

    assert load_settings(ui_config, path) == ui_config["settings_defaults"]


def test_menu_data_reads_files(tmp_path):
    (tmp_path / "circuit_city.json").write_text("{}", encoding="utf-8")
    (tmp_path / "circuit_harbor.json").write_text("{}", encoding="utf-8")
    (tmp_path / "rules.json").write_text(json.dumps({"race": {"min_laps": 1, "max_laps": 3}}))
    (tmp_path / "cost_presets.json").write_text(
        json.dumps({"presets": {"balanced": {}, "speed": {}}})
    )

    assert menu_data.available_circuits(tmp_path) == ["city", "harbor"]
    assert menu_data.lap_choices(tmp_path) == ["1", "2", "3"]
    assert menu_data.preset_names(tmp_path) == ["balanced", "speed"]
    assert menu_data.preset_names(tmp_path / "missing") == []
