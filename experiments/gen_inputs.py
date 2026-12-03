"""Seeded input generators for the experiments: graphs, items, events and standings.
Outputs are plain data so every experiment can build its own structures from them."""

import json
import math
import random
from dataclasses import asdict, dataclass
from functools import cmp_to_key
from pathlib import Path
from typing import Any

from srace.core.comparator import ChampionshipComparator

MAP_SIZE = 1000.0
STANDING_KINDS = ("random", "sorted", "reverse", "duplicates")


@dataclass(slots=True)
class StandingRecord:
    racer_id: int
    points: int
    wins: int
    position_sum: int
    fastest_lap: float | None


def road_length(first: tuple, second: tuple, rng: random.Random) -> float:
    # Never shorter than the straight line, so the A* heuristic stays admissible.
    straight = math.dist(first, second)
    return round(straight * (1.0 + 0.5 * rng.random()), 3)


def geometric_graph(n: int, average_degree: int, seed: int) -> dict:
    """Connected random graph on n points with about n * average_degree / 2 edges."""
    rng = random.Random(seed)
    points = [(rng.uniform(0, MAP_SIZE), rng.uniform(0, MAP_SIZE)) for _ in range(n)]

    pairs = set()
    for vertex in range(1, n):
        pairs.add((rng.randrange(vertex), vertex))

    edge_target = min(n * average_degree // 2, n * (n - 1) // 2)
    while len(pairs) < edge_target:
        u, v = rng.randrange(n), rng.randrange(n)
        if u != v:
            pairs.add((min(u, v), max(u, v)))

    edges = []
    for u, v in sorted(pairs):
        edges.append((u, v, road_length(points[u], points[v], rng)))

    return {"points": points, "edges": edges}


def grid_graph(rows: int, cols: int, seed: int, spacing: float = 50.0) -> dict:
    rng = random.Random(seed)
    points = []
    for row in range(rows):
        for col in range(cols):
            points.append((col * spacing, row * spacing))

    edges = []
    for vertex in range(rows * cols):
        if vertex % cols != cols - 1:
            edges.append((vertex, vertex + 1, road_length(points[vertex], points[vertex + 1], rng)))
        if vertex + cols < rows * cols:
            below = vertex + cols
            edges.append((vertex, below, road_length(points[vertex], points[below], rng)))

    return {"points": points, "edges": edges}


def knapsack_items(n: int, max_cost: int, max_benefit: int, seed: int) -> list[tuple]:
    """Items as (item_id, cost, benefit) with whole-number cost and benefit."""
    rng = random.Random(seed)
    items = []
    for item_id in range(n):
        items.append((item_id, rng.randint(1, max_cost), rng.randint(1, max_benefit)))

    return items


def race_events(n: int, cancel_fraction: float, tie_heavy: bool, seed: int) -> list[dict]:
    rng = random.Random(seed)
    # Tie-heavy sets reuse a few trigger times so priority and sequence decide.
    distinct_times = 5 if tie_heavy else n * 10

    events = []
    for event_id in range(n):
        events.append(
            {
                "event_id": event_id,
                "trigger_time": rng.randrange(max(distinct_times, 1)) / 10,
                "priority": rng.randint(1, 6),
                "cancelled": rng.random() < cancel_fraction,
            }
        )

    return events


def standings(n: int, kind: str, seed: int) -> list[StandingRecord]:
    """Championship records in one of STANDING_KINDS order."""
    rng = random.Random(seed)
    spread = 3 if kind == "duplicates" else 250

    records = []
    for racer_id in range(n):
        lap = rng.choice([None, 60.0, 61.5]) if kind == "duplicates" else rng.uniform(55, 75)
        points = rng.randrange(spread)
        wins = rng.randrange(3)
        records.append(StandingRecord(racer_id, points, wins, rng.randrange(spread), lap))

    if kind in ("sorted", "reverse"):
        records = sorted(records, key=cmp_to_key(ChampionshipComparator()))
    if kind == "reverse":
        records.reverse()

    return records


def save_inputs(data: Any, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, default=asdict), encoding="utf-8")

    return path
