import random

import pytest

from srace.ui.camera import Camera


@pytest.fixture
def camera(ui_config) -> Camera:
    return Camera(ui_config["camera"], (800, 600))


def test_world_screen_round_trip(camera):
    camera.center_on(100, 50)
    camera.set_zoom(1.5)

    screen = camera.world_to_screen(130, 20)
    back = camera.screen_to_world(*screen)

    assert back == pytest.approx((130, 20))


def test_centre_of_view_maps_to_screen_centre(camera):
    camera.center_on(10, 20)

    assert camera.world_to_screen(10, 20) == (400, 300)


def test_zoom_snaps_and_clamps(camera):
    camera.set_zoom(1.234)
    assert camera.zoom == 1.2

    camera.set_zoom(50)
    assert camera.zoom == camera.max_zoom

    camera.set_zoom(0.01)
    assert camera.zoom == camera.min_zoom


def test_zoom_keeps_anchor_point_fixed(camera):
    anchor = (650, 120)
    world_before = camera.screen_to_world(*anchor)

    camera.zoom_in(anchor)

    assert camera.screen_to_world(*anchor) == pytest.approx(world_before)


def test_fit_shows_whole_rectangle(camera):
    camera.fit(0, 0, 1000, 500)

    left, top = camera.world_to_screen(0, 0)
    right, bottom = camera.world_to_screen(1000, 500)
    assert left >= 0 and top >= 0 and right <= 800 and bottom <= 600


def test_follow_moves_part_way_with_look_ahead(camera):
    camera.follow(100, 0, heading_x=1, heading_y=0)

    expected = (100 + camera.look_ahead) * camera.follow_lerp
    assert camera.x == pytest.approx(expected)


def test_trauma_decays_to_rest(camera):
    rng = random.Random(1)
    camera.add_trauma(0.5)

    camera.update(0.1, rng)
    assert 0 < camera.trauma < 0.5

    camera.update(5.0, rng)
    assert camera.trauma == 0
    assert camera.shake_x == 0 and camera.shake_y == 0
