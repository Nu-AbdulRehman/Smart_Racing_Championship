import time

import pytest

from srace.algorithms.shortest_path import dijkstra
from srace.core.graph import EdgeStatus
from srace.ui.explorer.state import WEIGHT_NAMES, ExplorerState, load_explorer_state
from srace.ui.theme import load_ui_config

CONFIG = load_ui_config()["explorer"]
HAND_MADE = ["harbor", "mountain", "city"]
CIRCUITS = HAND_MADE + ["generated"]
HARBOR_PIER_ROAD = 23
HARBOR_PIER = 20


def explorer(name: str, preset: str = "balanced") -> ExplorerState:
    return load_explorer_state(name, CONFIG, preset=preset)


def distance(edge) -> float:
    return edge.distance


@pytest.mark.parametrize("name", CIRCUITS)
def test_every_feature_has_data_on_every_circuit(name):
    state = explorer(name)

    assert state.report.ok
    assert state.reachable == set(state.graph.vertices)
    assert state.dead_ends
    assert state.cycle_edges

    assert state.options
    assert len(state.alternatives) >= 1
    assert state.selected_option() is not None


@pytest.mark.parametrize("name", CIRCUITS)
def test_race_plan_and_resource_advice_are_feasible(name):
    state = explorer(name)
    advice = state.advice

    assert state.race_plan.is_feasible
    assert advice.refuel.is_feasible
    assert advice.refuel_stops
    assert advice.pickups

    assert advice.optimal_value >= advice.quick_value
    spent = 0
    for item in advice.items:
        if item.item_id in advice.optimal_ids:
            spent += item.cost
    assert spent <= advice.budget


@pytest.mark.parametrize("preset", ["balanced", "speed", "economy", "safety"])
def test_generated_circuit_refuels_on_every_preset(preset):
    advice = explorer("generated", preset=preset).advice

    assert advice.refuel.is_feasible, advice.refuel.reason


def test_city_default_pair_shows_speed_and_safety_on_different_routes():
    state = explorer("city")

    speed = state.option_for("speed")
    safety = state.option_for("safety")
    assert speed is not safety
    assert len(state.options) >= 3


def test_astar_expands_no_more_than_dijkstra_for_the_same_cost():
    state = explorer("city")
    counts = state.search_counts

    assert counts.astar_expanded <= counts.dijkstra_expanded
    assert counts.astar_cost == pytest.approx(counts.dijkstra_cost)


def test_closing_the_pier_road_makes_the_pier_unreachable_and_warns():
    state = explorer("harbor")
    state.select_target(HARBOR_PIER)
    assert state.is_target_reachable()

    state.toggle_road(HARBOR_PIER_ROAD)
    assert state.graph.edges[HARBOR_PIER_ROAD].status == EdgeStatus.BLOCKED
    assert HARBOR_PIER not in state.reachable
    assert not state.is_target_reachable()
    assert state.options == []

    state.toggle_road(HARBOR_PIER_ROAD)
    assert state.is_target_reachable()


def test_custom_weights_replan_live():
    state = explorer("city", preset="custom")
    for name in WEIGHT_NAMES:
        state.set_weight(name, 1.0 if name == "distance" else 0.0)

    shortest = dijkstra(state.graph, state.source, state.target, distance)
    assert state.option_for("custom").path_edges == shortest.path_edges
    assert state.race_plan.is_feasible


def test_slider_moves_skip_the_dfs_alternatives(monkeypatch):
    state = explorer("city", preset="custom")
    calls = []

    def counting_search(*args, **kwargs):
        calls.append(args)
        return []

    monkeypatch.setattr("srace.ui.explorer.state.bounded_simple_paths", counting_search)
    state.set_weight("distance", 0.5)

    assert calls == []
    assert state.option_for("custom") is not None


def test_the_slowest_city_pair_answers_within_a_second():
    state = explorer("city")
    started = time.perf_counter()

    state.select_source(5)
    state.select_target(31)

    assert time.perf_counter() - started < 1.0
    assert state.options
    assert len(state.alternatives) <= CONFIG["max_alternatives"]


def test_cycling_presets_moves_the_highlighted_row():
    state = explorer("city")
    seen = set()

    for _ in range(len(state.preset_names)):
        rows, highlight = state.table_rows()
        assert len(rows) == len(state.options)
        assert state.preset in state.options[highlight].labels
        seen.add(state.preset)
        state.cycle_preset()

    assert seen == set(state.preset_names)


def test_selecting_the_source_as_target_gives_an_empty_route():
    state = explorer("harbor")
    state.select_target(state.source)

    assert state.selected_option().path_edges == []


def test_rejected_candidate_shows_its_validator_reasons():
    state = explorer(CONFIG["rejected_track"])

    assert not state.report.ok
    assert state.report.reasons
