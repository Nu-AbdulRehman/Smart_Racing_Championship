import json
from dataclasses import replace

from srace.core.cost import load_presets, reference_from_dict
from srace.core.track_io import track_from_dict
from srace.engine.headless import default_entrants
from srace.engine.pickup_planner import PickupPlanner, lap_points
from srace.engine.player import PlayerDriver
from srace.engine.race import RaceEngine
from tests.engine.race_helpers import RULES, TINY_TRACK, labels, run

# Long nitro and a wide budget make the 32 s round trip to the pickup at vertex 4 worth it.
GENEROUS = replace(
    RULES,
    nitro=replace(RULES.nitro, duration=150.0, start_charges=0),
    pickups=replace(RULES.pickups, detour_budget=60.0),
)


def tiny_with_nitro():
    """The tiny loop with its dead end (vertex 4, off the station) turned into a nitro pickup."""
    raw = json.loads(TINY_TRACK.read_text(encoding="utf-8"))
    raw["vertices"][4]["type"] = "nitro_pickup"

    return track_from_dict(raw)


def race_with_player(rules, start_fuel: int | None = None):
    if start_fuel is not None:
        rules = replace(rules, fuel=replace(rules.fuel, start_fuel=start_fuel))

    track = tiny_with_nitro()
    reference = reference_from_dict(track.reference)
    player = PlayerDriver(load_presets(), reference, rules.fuel.difficulty_factor, "balanced")
    engine = RaceEngine(rules, track, default_entrants(track, rules, player))
    engine.start()

    return engine, player


def plan_for(engine, player):
    racer = engine.slot_of(0).racer
    return PickupPlanner(engine, racer, player.route, player.model).plan()


def test_lap_points_stop_at_the_lap_line():
    engine, player = race_with_player(RULES)
    points = lap_points(engine.track, engine.slot_of(0).racer, player.route)

    assert points[0] == (0, 0)
    assert points[-1][1] == engine.track.lap_boundary_vertex
    assert len(points) < len(player.route) + 1


def test_detour_that_costs_more_than_it_saves_is_left_out():
    engine, player = race_with_player(RULES)

    assert plan_for(engine, player).options == []


def test_worthwhile_nitro_detour_is_chosen_by_dp_and_greedy():
    engine, player = race_with_player(GENEROUS)
    plan = plan_for(engine, player)

    (nitro,) = plan.options
    assert (nitro.kind, nitro.vertex_id) == ("nitro", 4)
    assert 0 < nitro.cost <= plan.budget < nitro.benefit + plan.budget
    assert plan.dp_chosen == plan.greedy_chosen == [nitro.item_id]
    assert plan.dp_value == nitro.benefit and plan.is_feasible


def test_fuel_item_appears_only_when_the_tank_is_short():
    engine, player = race_with_player(GENEROUS, start_fuel=12)
    kinds = [option.kind for option in plan_for(engine, player).options]

    assert "fuel" in kinds and kinds.count("fuel") == 1


def test_followed_plan_is_drivable_and_collects_the_pickup():
    engine, player = race_with_player(GENEROUS)
    plan = plan_for(engine, player)

    here = engine.slot_of(0).racer.current_vertex
    for edge_id in plan.route_edges:
        edge = engine.graph.edges[edge_id]
        assert here in (edge.u, edge.v)
        here = edge.other(here)

    player.follow(plan.route_edges, plan.stop_vertices)
    run(engine)

    assert "NITRO_PICKUP" in labels(engine)
    assert engine.results[0].laps_done == engine.track.laps
