from pathlib import Path

import pygame
import pytest

from srace.core.track_io import load_track
from srace.ui.theme import load_ui_config

TINY_TRACK = Path(__file__).resolve().parents[1] / "data" / "tiny_track.json"


@pytest.fixture
def ui_config() -> dict:
    return load_ui_config()


@pytest.fixture
def display():
    pygame.init()
    surface = pygame.display.set_mode((640, 360))
    yield surface
    pygame.quit()


@pytest.fixture
def tiny_track():
    return load_track(TINY_TRACK)
