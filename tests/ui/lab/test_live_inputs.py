import pytest

from srace.core.graph import EdgeStatus
from srace.core.models import Racer
from srace.core.rules import load_rules
from srace.core.track_io import load_track
from srace.engine.championship import Championship
from srace.engine.progress import next_target
from srace.ui.lab import data_replay
from srace.ui.lab.inputs import build_inputs
from srace.ui.lab.live import LabData, player_of, race_until, with_race_state, with_standings
from srace.ui.lab.runs import run_algorithm
from srace.ui.menu_data import TRACKS_DIR
from srace.ui.theme import load_ui_config

RULES = load_rules()
LAB = load_ui_config()["lab"]


def harbor():
    return load_track(TRACKS_DIR / "circuit_harbor.json")


@pytest.fixture(scope="module")
def race():
    return race_until(harbor(), RULES, LAB["race_state_seconds"])


def test_race_state_routes_from_the_player_with_live_fuel(race):
    inputs = with_race_state(build_inputs(race.track, 7, RULES, LAB), race)
    player = player_of(race)

    assert race.time >= LAB["race_state_seconds"]
    assert inputs.source == player.current_vertex
    assert inputs.target == next_target(player, race.track)
    assert inputs.start_fuel == player.fuel
    assert inputs.stops[0].stop_id == player.current_vertex


def test_live_route_never_uses_a_closed_road(race):
    inputs = with_race_state(build_inputs(race.track, 7, RULES, LAB), race)
    dijkstra = run_algorithm("dijkstra", inputs)[0]

    for edge_id in dijkstra.result.path_edges:
        assert race.track.graph.edges[edge_id].status != EdgeStatus.BLOCKED


def test_race_state_ranks_the_projected_standings(race):
    inputs = with_race_state(build_inputs(race.track, 7, RULES, LAB), race)
    run = run_algorithm("merge_sort", inputs)[0]

    final = data_replay.merge_state(run, len(run.steps))

    assert len(inputs.records) == len(race.slots)
    assert final.values == run.result


def test_standings_come_from_the_championship_passed_in():
    racers = [Racer(0, "A"), Racer(1, "B"), Racer(2, "C")]
    championship = Championship(RULES, racers)
    championship.entry(2).points = 40

    data = LabData(LAB, RULES, championship=championship)
    inputs = data.inputs(harbor(), 7)

    assert data.title == "STANDINGS"
    assert inputs.records == championship.entries
    assert inputs.top_k <= 3


def test_top_k_never_asks_for_more_than_the_records():
    inputs = build_inputs(harbor(), 7, RULES, LAB)
    small = with_standings(inputs, inputs.records[:2])

    assert small.top_k == 2
