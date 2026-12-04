import pytest
from hypothesis import given
from hypothesis import strategies as st

from srace.algorithms.knapsack import KnapsackItem, dp_knapsack, greedy_knapsack
from srace.core.instrumentation import Counters, Tracer
from tests.algorithms.oracles import brute_force_knapsack


def make_items(pairs: list[tuple[int, int]]) -> list[KnapsackItem]:
    items = []

    for item_id, (cost, benefit) in enumerate(pairs):
        items.append(KnapsackItem(item_id, cost, benefit))

    return items


def chosen_value(items: list[KnapsackItem], chosen: list[int]) -> int:
    by_id = {item.item_id: item for item in items}
    return sum(by_id[item_id].benefit for item_id in chosen)


def chosen_cost(items: list[KnapsackItem], chosen: list[int]) -> int:
    by_id = {item.item_id: item for item in items}
    return sum(by_id[item_id].cost for item_id in chosen)


def test_specification_example_greedy_takes_a_and_dp_takes_b_and_c():
    # A costs 6 for 30, B and C cost 5 for 24 each; the budget is 10.
    items = make_items([(6, 30), (5, 24), (5, 24)])

    greedy_value, greedy_chosen = greedy_knapsack(items, 10)
    dp_value, dp_chosen, _ = dp_knapsack(items, 10)

    assert (greedy_value, greedy_chosen) == (30, [0])
    assert (dp_value, sorted(dp_chosen)) == (48, [1, 2])


def test_no_items_gives_zero():
    value, chosen, table = dp_knapsack([], 10)

    assert value == 0
    assert chosen == []
    assert len(table) == 1


def test_zero_budget_takes_only_free_items():
    items = make_items([(0, 4), (3, 9)])

    value, chosen, _ = dp_knapsack(items, 0)

    assert value == 4
    assert chosen == [0]


def test_item_larger_than_budget_is_never_taken():
    items = make_items([(11, 100), (4, 5)])

    value, chosen, _ = dp_knapsack(items, 10)

    assert value == 5
    assert chosen == [1]


def test_table_has_one_row_per_item_and_one_column_per_budget_unit():
    items = make_items([(2, 3), (3, 4)])

    _, _, table = dp_knapsack(items, 5)

    assert len(table) == 3
    assert len(table[0]) == 6
    assert table[2][5] == 7


def test_negative_budget_or_cost_is_rejected():
    with pytest.raises(ValueError):
        dp_knapsack([], -1)

    with pytest.raises(ValueError):
        dp_knapsack(make_items([(-2, 5)]), 10)


def test_greedy_worse_when_best_ratio_wastes_budget():
    # Team counterexample 1: the best-ratio item leaves 4 units that nothing fits.
    items = make_items([(6, 7), (5, 5), (5, 5)])

    greedy_value, greedy_chosen = greedy_knapsack(items, 10)
    dp_value, dp_chosen, _ = dp_knapsack(items, 10)

    assert (greedy_value, greedy_chosen) == (7, [0])
    assert (dp_value, dp_chosen) == (10, [1, 2])


def test_greedy_worse_when_small_item_blocks_large_one():
    # Team counterexample 2: a tiny high-ratio item uses the unit the big item needed.
    items = make_items([(1, 2), (50, 60)])

    greedy_value, _ = greedy_knapsack(items, 50)
    dp_value, dp_chosen, _ = dp_knapsack(items, 50)

    assert greedy_value == 2
    assert (dp_value, dp_chosen) == (60, [1])


def test_greedy_takes_free_items_first_and_skips_worthless_ones():
    items = make_items([(5, 5), (0, 0), (0, 3), (5, 10)])

    value, chosen = greedy_knapsack(items, 5)

    assert value == 13
    assert chosen == [2, 3]


def test_greedy_equal_ratio_goes_to_lower_id():
    items = make_items([(4, 8), (2, 4), (2, 4)])

    value, chosen = greedy_knapsack(items, 4)

    assert value == 8
    assert chosen == [0]


def test_greedy_skips_item_that_does_not_fit_and_keeps_going():
    items = make_items([(8, 40), (5, 20), (2, 4)])

    value, chosen = greedy_knapsack(items, 10)

    assert value == 44
    assert chosen == [0, 2]


def test_dp_emits_one_dp_cell_per_table_cell():
    items = make_items([(2, 3), (3, 4), (4, 5)])
    counters = Counters()
    tracer = Tracer()

    dp_knapsack(items, 6, counters=counters, tracer=tracer)

    assert counters.get("dp_cell") == 3 * 7
    first_cell = tracer.steps[0]
    assert first_cell.kind == "dp_cell"
    assert set(first_cell.payload) == {"row", "col", "value", "took"}


def test_greedy_counts_heap_work():
    items = make_items([(2, 3), (3, 4), (4, 5)])
    counters = Counters()

    greedy_knapsack(items, 6, counters=counters)

    assert counters.get("heap_push") == 3
    assert counters.get("visit") == 3


item_lists = st.lists(st.tuples(st.integers(0, 12), st.integers(0, 30)), max_size=12)


@given(item_lists, st.integers(0, 40))
def test_dp_equals_brute_force(pairs: list, budget: int):
    items = make_items(pairs)

    value, chosen, _ = dp_knapsack(items, budget)
    best_value, _ = brute_force_knapsack(items, budget)

    assert value == best_value
    assert chosen_value(items, chosen) == value
    assert chosen_cost(items, chosen) <= budget


@given(item_lists, st.integers(0, 40))
def test_greedy_is_feasible_and_never_beats_dp(pairs: list, budget: int):
    items = make_items(pairs)

    greedy_value, chosen = greedy_knapsack(items, budget)
    dp_value, _, _ = dp_knapsack(items, budget)

    assert chosen_cost(items, chosen) <= budget
    assert chosen_value(items, chosen) == greedy_value
    assert greedy_value <= dp_value


def test_dp_equals_brute_force_for_fifteen_items():
    pairs = [(3 + index % 7, 5 + (index * 7) % 11) for index in range(15)]
    items = make_items(pairs)

    value, _, _ = dp_knapsack(items, 30)

    assert value == brute_force_knapsack(items, 30)[0]
