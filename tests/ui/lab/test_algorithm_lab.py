import pygame
import pytest

from srace.ui.app import App
from srace.ui.scenes.algorithm_lab import ALGORITHM_KEYS, AlgorithmLabScene
from srace.ui.scenes.main_menu import MainMenuScene


@pytest.fixture
def lab(ui_config):
    app = App(ui_config)
    app.register("algorithm_lab", AlgorithmLabScene)
    app.push(MainMenuScene(app))
    app.open_screen("algorithm_lab")

    yield app.scene
    pygame.quit()


def press(scene: AlgorithmLabScene, key: int) -> None:
    scene.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))


def test_menu_opens_the_lab(lab):
    assert isinstance(lab, AlgorithmLabScene)
    assert lab.circuits


@pytest.mark.parametrize("position", range(len(ALGORITHM_KEYS)))
def test_every_algorithm_steps_forward_and_back(lab, position):
    lab.algorithm_index = position
    lab.load()
    surface = lab.app.screen

    for _ in range(5):
        press(lab, pygame.K_RIGHT)
        lab.draw(surface)
    assert lab.step_index == min(5, lab.total_steps)

    press(lab, pygame.K_END)
    lab.draw(surface)
    press(lab, pygame.K_LEFT)
    lab.draw(surface)

    assert lab.step_index == lab.total_steps - 1


def test_play_advances_at_the_chosen_speed(lab):
    press(lab, pygame.K_SPACE)
    speed = lab.lab["speeds"][lab.speed_index]

    lab.update(1.0)

    assert lab.step_index == min(speed, lab.total_steps)


def test_switching_algorithm_and_circuit_reloads(lab):
    press(lab, pygame.K_RIGHTBRACKET)
    press(lab, pygame.K_c)

    assert lab.algorithm == ALGORITHM_KEYS[1]
    assert lab.circuit_index == 1
    assert lab.step_index == 0


def test_side_by_side_runs_dijkstra_and_astar(lab):
    lab.algorithm_index = ALGORITHM_KEYS.index("compare")
    lab.load()

    names = [run.algorithm for run in lab.runs]
    assert names == ["dijkstra", "astar"]
    assert lab.runs[0].result.cost == pytest.approx(lab.runs[1].result.cost)


def test_s_cycles_seeded_race_and_standings_data(lab):
    titles = [lab.data.title]
    for _ in range(3):
        press(lab, pygame.K_s)
        titles.append(lab.data.title)

    assert titles == ["SEEDED DATA", "LIVE RACE", "STANDINGS", "SEEDED DATA"]


def test_every_algorithm_replays_on_the_live_race(lab):
    press(lab, pygame.K_s)

    for position in range(len(ALGORITHM_KEYS)):
        lab.algorithm_index = position
        lab.load()
        press(lab, pygame.K_END)
        lab.draw(lab.app.screen)

        assert lab.step_index == lab.total_steps


def test_dashboard_lab_button_opens_its_standings(ui_config):
    from srace.engine.championship import championship_tracks
    from srace.ui.scenes.dashboard import DashboardScene

    app = App(ui_config)
    app.register("algorithm_lab", AlgorithmLabScene)
    dashboard = DashboardScene(app, tracks=championship_tracks()[:1])
    app.push(dashboard)

    dashboard.open_lab()

    assert app.scene.data.source == "standings"
    assert app.scene.data.championship is dashboard.championship
    pygame.quit()
