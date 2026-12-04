import time

import pygame

from srace.ui.app import App
from srace.ui.scenes.base import Scene
from srace.ui.scenes.track_preview import TrackPreviewScene


class RecordingScene(Scene):
    def __init__(self, app, name: str, log: list) -> None:
        super().__init__(app)
        self.name = name
        self.log = log
        self.steps = 0

    def enter(self) -> None:
        self.log.append(f"enter {self.name}")

    def exit(self) -> None:
        self.log.append(f"exit {self.name}")

    def step(self, dt: float) -> None:
        self.steps += 1


def test_scene_stack_calls_enter_and_exit(ui_config):
    app = App(ui_config)
    log = []

    app.push(RecordingScene(app, "menu", log))
    app.push(RecordingScene(app, "race", log))
    app.pop()
    app.replace(RecordingScene(app, "lab", log))

    expected = ["enter menu", "exit menu", "enter race", "exit race", "enter menu"]
    assert log == expected + ["exit menu", "enter lab"]
    pygame.quit()


def test_popping_last_scene_stops_app(ui_config):
    app = App(ui_config)
    app.push(RecordingScene(app, "only", []))

    app.pop()

    assert not app.is_running
    pygame.quit()


def test_fixed_steps_follow_time_scale(ui_config):
    app = App(ui_config)
    scene = RecordingScene(app, "race", [])
    app.push(scene)

    app.frame(0.5)
    assert scene.steps == ui_config["max_steps_per_frame"]

    scene.steps = 0
    app.time_scale = 2.0
    app.frame(4 / ui_config["simulation_rate"])
    assert scene.steps == 8

    scene.steps = 0
    app.time_scale = 0.0
    app.frame(0.1)
    assert scene.steps == 0
    pygame.quit()


def test_preview_pans_and_zooms_at_frame_rate(ui_config, tiny_track):
    app = App(ui_config)
    scene = TrackPreviewScene(app, tiny_track)
    app.push(scene)
    app.frame(1 / 60)

    start = time.perf_counter()
    for index in range(60):
        scene.camera.pan_screen(3, 1)
        if index % 20 == 0:
            scene.camera.zoom_in()
        app.frame(1 / 60)

    # 60 frames, including zoom cache rebuilds, must fit in one second.
    assert time.perf_counter() - start < 1.0
    pygame.quit()
