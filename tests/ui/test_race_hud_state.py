from dataclasses import replace

import pytest

from srace.core.cost import load_presets, reference_from_dict
from srace.core.rules import load_rules
from srace.engine.headless import default_entrants
from srace.engine.player import PlayerDriver
from srace.engine.race import RaceEngine
from srace.ui.hud import format_time
from srace.ui.race_hud_state import RefuelPrompt
from srace.ui.race_view import point_along

RULES = load_rules()


def test_format_time_pads_seconds_and_shows_a_dash_without_a_time():
    assert format_time(83.456) == "1:23.46"
    assert format_time(5.0) == "0:05.00"
    assert format_time(None) == "-:--.--"


def test_point_along_walks_the_polyline_by_length():
    points = [(0.0, 0.0), (10.0, 0.0), (10.0, 30.0)]

    assert point_along(points, 0.0)[0] == (0.0, 0.0)
    assert point_along(points, 0.25)[0] == (10.0, 0.0)
    (x, y), direction = point_along(points, 0.625)
    assert (x, y) == pytest.approx((10.0, 15.0)) and direction == (0.0, 30.0)


def test_refuel_prompt_opens_on_the_road_into_a_station(tiny_track):
    rules = replace(RULES, fuel=replace(RULES.fuel, start_fuel=12))
    reference = reference_from_dict(tiny_track.reference)
    player = PlayerDriver(load_presets(), reference, rules.fuel.difficulty_factor, "balanced")
    engine = RaceEngine(rules, tiny_track, default_entrants(tiny_track, rules, player))
    prompt = RefuelPrompt(step=5)

    while engine.slot_of(0).racer.edge_id != 2:
        engine.step(engine.fixed_dt)
        prompt.update(engine, player)

    assert prompt.is_open and prompt.amount == prompt.recommended > 0

    for _ in range(50):
        prompt.adjust(engine, 1)
    assert prompt.amount == rules.fuel.max_purchase

    prompt.accept(player)
    assert prompt.is_accepted and player.refuel_request == rules.fuel.max_purchase
