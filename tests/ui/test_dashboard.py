import pygame
import pytest

from srace.core.models import RaceResult
from srace.engine.championship import championship_tracks
from srace.ui.app import App
from srace.ui.scenes.dashboard import DashboardScene
from srace.ui.scenes.main_menu import MainMenuScene

HARBOR = championship_tracks()[:1]


@pytest.fixture
def app(ui_config):
    application = App(ui_config)
    application.push(MainMenuScene(application))

    yield application
    pygame.quit()


def play_round(app: App, dashboard: DashboardScene) -> None:
    dashboard.ask()
    app.frame(1 / 60)
    app.frame(1 / 60)


def test_menu_opens_the_dashboard(app):
    app.register("championship", DashboardScene)
    app.open_screen("championship", seed=7)

    assert isinstance(app.scene, DashboardScene)
    assert len(app.scene.championship.entries) == 4


def test_headless_round_fills_results_and_crowns_a_champion(app):
    dashboard = DashboardScene(app, tracks=HARBOR)
    app.push(dashboard)

    play_round(app, dashboard)

    assert dashboard.is_over
    assert len(dashboard.last_results) == 4
    assert dashboard.subtitle().startswith("Champion")


def test_sort_switch_reports_its_own_comparisons_and_agreement(app):
    dashboard = DashboardScene(app, tracks=HARBOR)
    app.push(dashboard)
    play_round(app, dashboard)
    merge = dashboard.report

    dashboard.pick(2)

    assert dashboard.report.method == "heap"
    assert dashboard.report.standings == merge.standings
    assert dashboard.report.comparisons > 0
    assert dashboard.report.is_agreed


def test_registered_racing_screen_plays_the_round(app):
    opened = []

    def fake_racing(application, on_finish, **options):
        opened.append(options)
        on_finish(
            [
                RaceResult(racer_id, "harbor", racer_id + 1, 90.0, 3, 36, 30.0)
                for racer_id in range(4)
            ]
        )
        return MainMenuScene(application)

    app.register("racing", fake_racing)
    dashboard = DashboardScene(app, seed=7, tracks=HARBOR)
    app.push(dashboard)

    play_round(app, dashboard)

    assert opened[0]["seed"] == 7
    assert opened[0]["championship"] is dashboard.championship
    assert dashboard.championship.entry(0).points == 25 + 1


def test_done_after_the_final_round_goes_back(app):
    dashboard = DashboardScene(app, tracks=HARBOR)
    app.push(dashboard)
    play_round(app, dashboard)

    dashboard.ask()

    assert isinstance(app.scene, MainMenuScene)


def test_champion_raises_the_podium_and_launches_confetti(app):
    dashboard = DashboardScene(app, tracks=HARBOR)
    app.push(dashboard)
    play_round(app, dashboard)

    assert dashboard.vfx.active("podium")
    assert dashboard.vfx.screen_particles.alive > 0
    assert dashboard.podium_rise() < 1.0

    app.settings["reduced_motion"] = True
    assert dashboard.podium_rise() == 1.0
