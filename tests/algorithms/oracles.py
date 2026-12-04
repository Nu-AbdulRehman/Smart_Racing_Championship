"""Brute-force oracles for the resource algorithms; tests and experiments only."""

from itertools import combinations


def brute_force_knapsack(items: list, budget: int) -> tuple:
    """Best (value, chosen ids) over every subset. Time O(2^n * n)."""
    best_value = 0
    best_ids: list[int] = []

    for size in range(len(items) + 1):
        for subset in combinations(items, size):
            cost = sum(item.cost for item in subset)
            value = sum(item.benefit for item in subset)

            if cost <= budget and value > best_value:
                best_value = value
                best_ids = [item.item_id for item in subset]

    return best_value, best_ids
