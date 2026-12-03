import pygame
import pytest

from srace.ui.app import App
from srace.ui.scenes.algorithm_lab import AlgorithmLabScene
from srace.ui.scenes.main_menu import MainMenuScene
from srace.ui.track_renderer import dots_along


class RecordingSound:
    """Stands in for SoundManager and remembers what was asked for."""

    def __init__(self, real) -> None:
        self.config = real.config
        self.played = []
        self.music = []
        self.volumes = {}

    def play(self, sound_key, variant=None, **options):
        self.played.append(sound_key)

    def play_music(self, name):
        self.music.append(name)

    def set_volume(self, bus, value):
        self.volumes[bus] = value

    def update(self, dt):
        pass


@pytest.fixture
def app(ui_config):
    application = App(ui_config)
    application.sound = RecordingSound(application.sound)

    yield application
    pygame.quit()


def press(app: App, key: int) -> None:
    pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key))
    app.frame(1 / 60)


def test_menu_plays_music_hover_click_and_back(app):
    app.push(MainMenuScene(app))
    press(app, pygame.K_DOWN)
    press(app, pygame.K_DOWN)
    press(app, pygame.K_RETURN)
    press(app, pygame.K_ESCAPE)

    assert app.sound.music[0] == "menu"
    assert app.sound.played == ["ui_hover", "ui_hover", "ui_click", "ui_back"]


def test_settings_volumes_reach_the_mixer(app):
    app.settings["music_volume"] = 0.3

    app.apply_volumes()

    assert app.sound.volumes["music"] == 0.3


def test_lab_ticks_on_each_step_and_chimes_at_the_end(app):
    lab = AlgorithmLabScene(app)
    app.push(lab)

    lab.step_forward()
    lab.step_back()
    lab.go_to_end()

    assert app.sound.played[0] in ("lab_visit", "lab_relax", "lab_swap")
    assert app.sound.played[-1] == "lab_done"
    assert len(app.sound.played) == 2


def test_lab_path_dots_stop_with_reduced_motion(app):
    lab = AlgorithmLabScene(app)
    lab.update(1.0)
    moved = lab.path_offset

    app.settings["reduced_motion"] = True
    lab.update(1.0)

    assert moved > 0
    assert lab.path_offset == moved


def test_dot_offset_shifts_every_dot():
    still = dots_along([(0, 0), (100, 0)], 10)
    moved = dots_along([(0, 0), (100, 0)], 10, offset=4)

    assert moved[0] == (4, 0)
    assert len(still) == 10
