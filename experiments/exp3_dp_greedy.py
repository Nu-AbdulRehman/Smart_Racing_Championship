"""Experiment 3: 0/1 knapsack DP against greedy, and the refuelling DP at two fuel units.
Run: python -m experiments.exp3_dp_greedy [--quick]"""

import argparse
import json
import random

from experiments.gen_inputs import knapsack_items
from experiments.harness import RAW_RESULTS_DIR, Case, measure, summarize, write_csv
from srace.algorithms.knapsack import KnapsackItem, dp_knapsack, greedy_knapsack
from srace.algorithms.refuel import RouteStop, plan_refuel
from tests.algorithms.oracles import brute_force_knapsack

ITEM_COUNTS = (5, 10, 20, 50, 100, 200)
BUDGETS = (50, 500, 5000)
QUICK_ITEM_COUNTS = (5, 10)
QUICK_BUDGETS = (50, 500)

BRUTE_FORCE_COUNTS = (5, 10, 15, 20)
QUICK_BRUTE_FORCE_COUNTS = (5, 10)
BRUTE_FORCE_BUDGET = 50

STOP_COUNTS = (5, 10, 20, 40)
QUICK_STOP_COUNTS = (5, 10)
# Whole units match the game (C = 100, 40 per stop); tenths scale both by 10.
FUEL_UNITS = {"whole": 1, "tenths": 10}
TANK = 100
MAX_PURCHASE = 40
STOP_TIME = 3.0

MAX_BENEFIT = 100
SEED_BASE = 3000
CHARTS_DIR = RAW_RESULTS_DIR.parent / "charts"

# Cases where greedy by benefit-per-cost loses to the DP: the specification's example
# (A costs 6 for 30, B and C cost 5 for 24; greedy 30, DP 48) and two team-made ones.
COUNTEREXAMPLES = {
    "specification_example": ([(6, 30), (5, 24), (5, 24)], 10),
    "best_ratio_wastes_budget": ([(6, 7), (5, 5), (5, 5)], 10),
    "small_item_blocks_large": ([(1, 2), (50, 60)], 50),
}


def make_items(pairs: list[tuple]) -> list[KnapsackItem]:
    items = []

    for item_id, cost, benefit in pairs:
        items.append(KnapsackItem(item_id, cost, benefit))

    return items


def random_items(n: int, budget: int, seed: int) -> list[KnapsackItem]:
    # Costs up to B/5 so roughly five to ten items fit, whatever the budget.
    max_cost = max(10, budget // 5)
    return make_items(knapsack_items(n, max_cost, MAX_BENEFIT, seed))


def run_dp(data: tuple, counters=None):
    items, budget = data
    return dp_knapsack(items, budget, counters=counters)


def run_greedy(data: tuple, counters=None):
    items, budget = data
    return greedy_knapsack(items, budget, counters=counters)


KNAPSACK_ALGORITHMS = {"dp_knapsack": run_dp, "greedy_knapsack": run_greedy}


def seed_for(n: int, budget: int) -> int:
    return SEED_BASE + n * 10 + budget


def fixed_input(data: tuple):
    def same_input() -> tuple:
        return data

    return same_input


def knapsack_timing_rows(counts: tuple, budgets: tuple) -> list[dict]:
    rows = []

    for n in counts:
        for budget in budgets:
            seed = seed_for(n, budget)
            data = (random_items(n, budget, seed), budget)

            for name, function in KNAPSACK_ALGORITHMS.items():
                case = Case("exp3", name, n, budget, "random_items", seed)
                rows.extend(measure(case, function, fixed_input(data)))

    return rows


def quality_rows(counts: tuple, budgets: tuple) -> list[dict]:
    """Benefit and items chosen by each method on the same inputs as the timing runs."""
    rows = []

    for n in counts:
        for budget in budgets:
            items = random_items(n, budget, seed_for(n, budget))
            dp_value, dp_chosen, _ = dp_knapsack(items, budget)
            greedy_value, greedy_chosen = greedy_knapsack(items, budget)

            rows.append(
                {
                    "n": n,
                    "budget": budget,
                    "dp_benefit": dp_value,
                    "greedy_benefit": greedy_value,
                    "greedy_over_dp": round(greedy_value / dp_value, 4) if dp_value else 1.0,
                    "dp_items": len(dp_chosen),
                    "greedy_items": len(greedy_chosen),
                    "dp_states": (n + 1) * (budget + 1),
                }
            )

    return rows


def brute_force_rows(counts: tuple) -> list[dict]:
    rows = []

    for n in counts:
        items = random_items(n, BRUTE_FORCE_BUDGET, SEED_BASE + n)
        dp_value, _, _ = dp_knapsack(items, BRUTE_FORCE_BUDGET)
        brute_value, _ = brute_force_knapsack(items, BRUTE_FORCE_BUDGET)

        row = {"n": n, "budget": BRUTE_FORCE_BUDGET, "dp": dp_value, "brute_force": brute_value}
        row["matches"] = dp_value == brute_value
        rows.append(row)

    return rows


def counterexample_rows() -> list[dict]:
    rows = []

    for name, (pairs, budget) in COUNTEREXAMPLES.items():
        numbered = []
        for item_id, (cost, benefit) in enumerate(pairs):
            numbered.append((item_id, cost, benefit))

        items = make_items(numbered)
        dp_value, dp_chosen, _ = dp_knapsack(items, budget)
        greedy_value, greedy_chosen = greedy_knapsack(items, budget)

        rows.append(
            {
                "case": name,
                "budget": budget,
                "items": json.dumps(pairs),
                "greedy_benefit": greedy_value,
                "greedy_chosen": json.dumps(greedy_chosen),
                "dp_benefit": dp_value,
                "dp_chosen": json.dumps(dp_chosen),
            }
        )

    return rows


def refuel_route(stop_count: int, scale: int, seed: int) -> dict:
    """Every third stop sells fuel; each leg needs 5 to 15 whole units, scaled to the unit."""
    rng = random.Random(seed)
    stops = []
    for stop_id in range(stop_count + 1):
        stops.append(RouteStop(stop_id, stop_id % 3 == 1))

    legs = []
    for _ in range(stop_count):
        legs.append(rng.randint(5, 15) * scale)

    return {"stops": stops, "d": legs, "capacity": TANK * scale, "cap": MAX_PURCHASE * scale}


def run_refuel(route: dict, counters=None):
    capacity = route["capacity"]

    return plan_refuel(
        route["stops"],
        route["d"],
        capacity,
        capacity,
        STOP_TIME,
        counters=counters,
        max_purchase=route["cap"],
    )


def refuel_timing_rows(stop_counts: tuple) -> list[dict]:
    rows = []

    for stop_count in stop_counts:
        seed = SEED_BASE + stop_count

        for unit, scale in FUEL_UNITS.items():
            route = refuel_route(stop_count, scale, seed)
            case = Case("exp3", "plan_refuel", stop_count, route["capacity"], f"fuel_{unit}", seed)
            rows.extend(measure(case, run_refuel, fixed_input(route)))

    return rows


def dp_states(algorithm: str, n: int, size: int) -> int:
    """Table size: (n + 1) x (B + 1) for knapsack, (m + 1) x (C + 1) for refuelling."""
    if algorithm == "greedy_knapsack":
        return 0

    return (n + 1) * (size + 1)


def summary_table(rows: list[dict]) -> list[dict]:
    """Median, mean and stdev ns per (algorithm, input, n, B or C), with the DP cells filled."""
    groups: dict[tuple, list[dict]] = {}
    for row in rows:
        key = (row["algorithm"], row["input_kind"], row["n"], row["m_or_k"])
        groups.setdefault(key, []).append(row)

    table = []
    for (algorithm, kind, n, size), group in groups.items():
        counts = json.loads(group[0]["counters"])
        stats = summarize(group)
        table.append(
            {
                "algorithm": algorithm,
                "input": kind,
                "n": n,
                "budget_or_capacity": size,
                "median_ns": int(stats["median"]),
                "mean_ns": int(stats["mean"]),
                "stdev_ns": int(stats["stdev"]),
                "dp_cells": counts.get("dp_cell", 0),
                "dp_states": dp_states(algorithm, n, size),
                "compares": counts.get("compare", 0),
            }
        )

    return table


def series(table: list[dict], algorithm: str, kind: str, size: int | None = None) -> list[dict]:
    points = []

    for row in table:
        is_size = size is None or row["budget_or_capacity"] == size
        if row["algorithm"] == algorithm and row["input"] == kind and is_size:
            points.append(row)

    return points


def plot(table: list[dict], quality: list[dict], budgets: tuple, path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot

    figure, (left, middle, right) = pyplot.subplots(1, 3, figsize=(14, 4.2))

    for budget in budgets:
        for algorithm, style in (("dp_knapsack", "-o"), ("greedy_knapsack", "--s")):
            points = series(table, algorithm, "random_items", budget)
            counts = [row["n"] for row in points]
            times = [row["median_ns"] / 1e6 for row in points]
            left.loglog(counts, times, style, label=f"{algorithm.split('_')[0]} B={budget}")

        ratios = [row["greedy_over_dp"] for row in quality if row["budget"] == budget]
        counts = [row["n"] for row in quality if row["budget"] == budget]
        middle.semilogx(counts, ratios, "-o", label=f"B={budget}")

    for unit in FUEL_UNITS:
        points = series(table, "plan_refuel", f"fuel_{unit}")
        stops = [row["n"] for row in points]
        times = [row["median_ns"] / 1e6 for row in points]
        right.semilogy(stops, times, "-o", label=f"{unit} units")

    left.set(xlabel="items n", ylabel="median time (ms)", title="DP grows with B, greedy does not")
    middle.set(xlabel="items n", ylabel="greedy / DP benefit", title="Greedy quality")
    right.set(xlabel="route stops m", ylabel="median time (ms)", title="Refuel DP: unit size")
    for axes in (left, middle, right):
        axes.legend(fontsize=7)

    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=130)


def main() -> None:
    parser = argparse.ArgumentParser(description="Experiment 3: DP and greedy.")
    parser.add_argument("--quick", action="store_true", help="small sizes only")
    args = parser.parse_args()

    counts = QUICK_ITEM_COUNTS if args.quick else ITEM_COUNTS
    budgets = QUICK_BUDGETS if args.quick else BUDGETS
    brute_counts = QUICK_BRUTE_FORCE_COUNTS if args.quick else BRUTE_FORCE_COUNTS
    stop_counts = QUICK_STOP_COUNTS if args.quick else STOP_COUNTS

    rows = knapsack_timing_rows(counts, budgets) + refuel_timing_rows(stop_counts)
    write_csv(rows, RAW_RESULTS_DIR / "exp3_dp_greedy.csv")

    table = summary_table(rows)
    quality = quality_rows(counts, budgets)
    write_csv(table, RAW_RESULTS_DIR / "exp3_summary.csv")
    write_csv(quality, RAW_RESULTS_DIR / "exp3_quality.csv")
    write_csv(brute_force_rows(brute_counts), RAW_RESULTS_DIR / "exp3_brute_force.csv")
    write_csv(counterexample_rows(), RAW_RESULTS_DIR / "exp3_counterexamples.csv")

    plot(table, quality, budgets, CHARTS_DIR / "exp3_dp_greedy.png")
    for row in table:
        print(row)


if __name__ == "__main__":
    main()
