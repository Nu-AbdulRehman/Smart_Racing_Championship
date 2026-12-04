from dataclasses import replace

from srace.core.cost import CostWeights, load_presets, reference_from_dict
from srace.engine.player import PlayerDriver, decision_vertex, exits_from
from tests.engine.race_helpers import RULES, one_racer, run, tiny_track


def player_driver(track, preset: str = "balanced") -> PlayerDriver:
    reference = reference_from_dict(track.reference)
    return PlayerDriver(load_presets(), reference, RULES.fuel.difficulty_factor, preset)


def test_exits_skip_closed_roads_and_wrong_way_one_ways():
    track = tiny_track()

    # Vertex 2 touches roads 1, 2 and the one-way 4 (0 -> 2), which cannot be driven from 2.
    assert exits_from(track.graph, 2) == [1, 2]
    assert exits_from(track.graph, 0) == [0, 3, 4]


def test_chosen_exit_is_taken_at_the_next_vertex_then_autopilot_replans():
    track = tiny_track()
    driver = player_driver(track)
    engine = one_racer(track, driver)
    run(engine, seconds=1.0)

    # The autopilot heads for checkpoint 1 on road 0; the player turns back at vertex 1.
    driver.choose_exit(0)
    run(engine, seconds=11.0)

    racer = engine.slots[0].racer
    assert racer.edge_id == 0 and racer.current_vertex == 1
    assert decision_vertex(track.graph, racer) == 0


def test_requested_refuel_amount_is_used_once_then_the_autopilot_decides():
    track = tiny_track()
    driver = player_driver(track)
    engine = one_racer(track, driver)
    racer = engine.slots[0].racer

    driver.request_refuel(7)
    assert driver.want_refuel(engine, racer) == 7

    # A full tank needs nothing, so the autopilot buys nothing.
    assert driver.want_refuel(engine, racer) == 0


def test_recommendation_appears_only_on_the_way_to_an_open_station():
    track = tiny_track()
    low_fuel = replace(RULES, fuel=replace(RULES.fuel, start_fuel=12))
    driver = player_driver(track)
    engine = one_racer(track, driver, low_fuel)

    run(engine, seconds=1.0)
    assert driver.recommended_refuel(engine, engine.slots[0].racer) == 0

    # Road 2 leads into the station at vertex 3, and 12 units do not cover the lap.
    run(engine, seconds=22.0)
    racer = engine.slots[0].racer
    assert racer.edge_id == 2 and driver.recommended_refuel(engine, racer) > 0


def test_new_orders_let_a_waiting_car_retry_once():
    track = tiny_track()
    driver = player_driver(track)
    engine = one_racer(track, driver)
    engine.start()

    assert not driver.wants_retry()
    driver.set_preset(engine, engine.slots[0].racer, "speed")
    assert driver.preset == "speed" and driver.wants_retry() and not driver.wants_retry()

    driver.choose_exit(3)
    assert driver.wants_retry()


def test_nitro_request_starts_mid_road_and_charges_the_rest_of_it():
    track = tiny_track()
    engine = one_racer(track, player_driver(track))
    run(engine, seconds=5.0)

    # Half of road 0 is left: 3 units normally, 6 on nitro, so 2 extra rounded up.
    assert engine.request_nitro(0)
    assert engine.slots[0].entry_fuel == 3 + 2
    assert not engine.request_nitro(0)


def test_custom_weights_drive_the_custom_preset():
    track = tiny_track()
    reference = reference_from_dict(track.reference)
    weights = CostWeights(1.0, 0.0, 0.0, 0.0, 0.0)
    driver = PlayerDriver(
        load_presets(), reference, RULES.fuel.difficulty_factor, "custom", weights
    )

    assert driver.model.name == "custom"
    assert driver.model.weights == weights
    assert driver.preset_names()[-1] == "custom"


def test_custom_is_offered_only_when_weights_were_given():
    driver = player_driver(tiny_track())

    assert driver.preset_names() == list(load_presets().presets)
