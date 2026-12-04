import math

from srace.core.graph import EdgeStatus
from srace.ui.camera import Camera
from srace.ui.theme import Theme
from srace.ui.track_renderer import TrackRenderer, dots_along


def make_renderer(ui_config, track) -> TrackRenderer:
    return TrackRenderer(track, Theme("dark", ui_config), ui_config["track"])


def test_dots_are_evenly_spaced_across_corners():
    dots = dots_along([(0, 0), (10, 0), (10, 10)], 4)

    assert dots[:3] == [(0, 0), (4, 0), (8, 0)]
    assert math.dist(dots[2], dots[3]) <= 4
    assert len(dots) == 5


def test_draws_tiny_track_in_both_themes(ui_config, tiny_track, display):
    renderer = make_renderer(ui_config, tiny_track)
    camera = Camera(ui_config["camera"], display.get_size())
    camera.fit(*renderer.bounds)

    renderer.draw(display, camera)
    renderer.theme.switch("light")
    renderer.draw(display, camera)

    assert display.get_at((0, 0))[:3] == tuple(renderer.theme["bg.base"])[:3]


def test_cache_reused_per_zoom_and_rebuilt_on_theme_switch(ui_config, tiny_track, display):
    renderer = make_renderer(ui_config, tiny_track)

    first = renderer.static_surface(1.0)
    assert renderer.static_surface(1.0) is first

    renderer.theme.switch("light")
    assert renderer.static_surface(1.0) is not first


def test_blocked_road_route_and_ring_draw(ui_config, tiny_track, display):
    renderer = make_renderer(ui_config, tiny_track)
    camera = Camera(ui_config["camera"], display.get_size())
    camera.fit(*renderer.bounds)

    tiny_track.graph.set_edge_status(0, EdgeStatus.BLOCKED)
    renderer.draw(display, camera)
    renderer.draw_route(display, camera, [1, 2])
    renderer.draw_ring(display, camera, 1, pulse=0.5)


def test_partial_hatch_draws_on_an_open_road_mid_wipe(ui_config, tiny_track, display):
    renderer = make_renderer(ui_config, tiny_track)
    camera = Camera(ui_config["camera"], display.get_size())
    camera.fit(*renderer.bounds)

    renderer.draw(display, camera, {0: 0.5})
    renderer.draw(display, camera, {0: 0.0})

    assert tiny_track.graph.edges[0].status == EdgeStatus.OPEN
