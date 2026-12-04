from srace.core.graph import Edge, EffectiveEdge
from srace.core.models import Racer
from srace.engine import resources
from tests.engine.race_helpers import RULES, tiny_track


def test_edge_fuel_follows_the_formula_rounded_up():
    road = Edge(1, 0, 1, 100.0, 10.0, 3)
    hard = EffectiveEdge(False, 3.0, None, False, 0.0)
    easy = EffectiveEdge(False, 1.0, None, False, 0.0)

    assert resources.edge_fuel(road, easy, RULES, False) == 3
    assert resources.edge_fuel(road, hard, RULES, False) == 4
    assert resources.edge_fuel(road, easy, RULES, True) == 6


def test_recommend_refuel_numbers_stops_along_the_route():
    track = tiny_track()
    racer = Racer(0, "Solo", current_vertex=0, fuel=11)

    plan = resources.recommend_refuel(track.graph, racer, [0, 1, 2, 3, 0, 1], RULES)

    assert plan.is_feasible
    stop_id, amount = plan.purchases[0]
    assert len(plan.purchases) == 1 and stop_id == 3 and amount >= 10


def test_nitro_charges_respect_the_maximum():
    racer = Racer(0, "Solo", nitro_charges=RULES.nitro.max_charges)

    assert resources.add_nitro_charge(racer, RULES) is False
    assert resources.can_use_nitro(racer, 0.0)

    resources.start_nitro(racer, 0.0, RULES)
    assert not resources.can_use_nitro(racer, RULES.nitro.duration / 2)
