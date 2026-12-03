import pygame

from srace.ui.app import App
from srace.ui.scenes.vfx_debug import EVENT_KEYS, VFXDebugScene


def test_every_key_publishes_and_frames_render(ui_config, tiny_track):
    app = App(ui_config)
    scene = VFXDebugScene(app, tiny_track)
    app.push(scene)

    for key in EVENT_KEYS:
        event = pygame.event.Event(pygame.KEYDOWN, key=ord(key), unicode=key)
        scene.handle_event(event)
        app.frame(1 / 60)

    assert scene.vfx.effects
    pygame.quit()
