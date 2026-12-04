import pygame

from srace.ui.theme import Theme
from srace.ui.widgets.button import Button
from srace.ui.widgets.selector import Selector
from srace.ui.widgets.slider import Slider
from srace.ui.widgets.table import Table
from srace.ui.widgets.toast import Toast


def key_event(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=key)


def test_button_clicks_by_mouse_and_focused_enter(ui_config, display):
    clicks = []
    button = Button(
        Theme("dark", ui_config), ui_config["widgets"], (10, 10), "Play", lambda: clicks.append(1)
    )

    button.handle_event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=button.rect.center)
    )
    button.handle_event(key_event(pygame.K_RETURN))
    button.is_focused = True
    button.handle_event(key_event(pygame.K_RETURN))

    assert clicks == [1, 1]


def test_button_underline_grows_on_hover(ui_config, display):
    button = Button(Theme("dark", ui_config), ui_config["widgets"], (10, 10), "Play", lambda: None)
    button.handle_event(pygame.event.Event(pygame.MOUSEMOTION, pos=button.rect.center, rel=(0, 0)))

    button.update(1.0)
    button.draw(display)

    assert button.underline == 1.0


def test_slider_snaps_and_clamps(ui_config, display):
    values = []
    slider = Slider(
        Theme("dark", ui_config),
        ui_config["widgets"],
        (0, 0),
        "Music",
        (0, 1, 0.1),
        0.5,
        values.append,
    )
    slider.is_focused = True

    slider.handle_event(key_event(pygame.K_RIGHT))
    slider.set_value(7)
    slider.draw(display)

    assert values == [0.6, 1.0]


def test_selector_cycles_both_ways(ui_config, display):
    chosen = []
    selector = Selector(
        Theme("dark", ui_config),
        ui_config["widgets"],
        (0, 0),
        "Laps",
        ["1", "2", "3"],
        0,
        chosen.append,
    )
    selector.is_focused = True

    selector.handle_event(key_event(pygame.K_LEFT))
    selector.handle_event(key_event(pygame.K_RIGHT))
    selector.draw(display)

    assert chosen == [2, 0]
    assert selector.value == "1"


def test_table_and_toast_draw(ui_config, display):
    theme = Theme("light", ui_config)
    table = Table(theme, ui_config["widgets"], (0, 0), [("Pos", 60), ("Racer", 160)])
    table.set_rows([["1", "You"], ["2", "Opponent 1"]], highlight_row=0)
    table.draw(display)

    toast = Toast(theme, ui_config["widgets"])
    toast.show("Road blocked")
    toast.draw(display, 320, 20)
    toast.update(10)

    assert table.rect.height == 3 * ui_config["widgets"]["row_height"]
    assert not toast.is_visible()
