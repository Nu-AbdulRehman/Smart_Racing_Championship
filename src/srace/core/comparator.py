"""The single championship total order used by every sort and top-k function.
Entries need racer_id, points, wins, position_sum and fastest_lap (None if no lap)."""

import math
from typing import Any


def compare_values(first: float, second: float) -> int:
    if first < second:
        return -1

    if first > second:
        return 1

    return 0


def fastest_lap_or_infinity(entry: Any) -> float:
    if entry.fastest_lap is None:
        return math.inf

    return entry.fastest_lap


class ChampionshipComparator:
    """Returns -1 if `first` ranks above `second`, 1 if below, 0 if equal.
    Counts its own calls so the sorts can report comparisons."""

    def __init__(self) -> None:
        self.calls = 0

    def reset(self) -> None:
        self.calls = 0

    def __call__(self, first: Any, second: Any) -> int:
        self.calls += 1

        # Higher points and more wins rank first, so those two compare in reverse.
        result = compare_values(second.points, first.points)
        if result == 0:
            result = compare_values(second.wins, first.wins)

        if result == 0:
            result = compare_values(first.position_sum, second.position_sum)
        if result == 0:
            first_lap = fastest_lap_or_infinity(first)
            result = compare_values(first_lap, fastest_lap_or_infinity(second))

        if result == 0:
            result = compare_values(first.racer_id, second.racer_id)

        return result
