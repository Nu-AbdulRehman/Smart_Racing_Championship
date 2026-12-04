"""Loads config/rules.json into frozen records so no game code can change a rule mid-race.
Every engine constant comes from here; nothing is hard-coded."""

import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

DEFAULT_RULES_PATH = Path(__file__).resolve().parents[3] / "config" / "rules.json"


@dataclass(slots=True, frozen=True)
class FuelRules:
    max_fuel: int
    start_fuel: int
    difficulty_factor: float
    nitro_multiplier: float
    max_purchase: int
    stop_time: float
    ai_refuel_threshold: float


@dataclass(slots=True, frozen=True)
class NitroRules:
    max_charges: int
    start_charges: int
    speed_multiplier: float
    duration: float


@dataclass(slots=True, frozen=True)
class RaceRules:
    laps: int
    min_laps: int
    max_laps: int
    tick_rate: int
    time_limit_factor: float
    time_limit_extra: float
    hard_time_cap: float
    oil_speed_factor: float


@dataclass(slots=True, frozen=True)
class RecoveryRules:
    max_wait: float


@dataclass(slots=True, frozen=True)
class PickupRules:
    """Knapsack pickup planner: seconds of detour allowed, and the seconds per cost unit."""

    detour_budget: float
    cost_unit: float


@dataclass(slots=True, frozen=True)
class PointsRules:
    table: tuple[int, ...]
    fastest_lap_bonus: int


@dataclass(slots=True, frozen=True)
class EventRule:
    """Priority breaks ties between events at the same time (lower runs first).
    A duration of None lasts until a reverse event; default_value fills a script gap."""

    priority: int
    duration: float | None
    default_value: float | None = None


@dataclass(slots=True, frozen=True)
class Rules:
    fuel: FuelRules
    nitro: NitroRules
    race: RaceRules
    recovery: RecoveryRules
    pickups: PickupRules
    points: PointsRules
    events: MappingProxyType

    def event(self, name: str) -> EventRule:
        return self.events[name]


def build_events(raw_events: dict[str, Any]) -> MappingProxyType:
    events = {}

    for name, values in raw_events.items():
        events[name] = EventRule(**values)

    return MappingProxyType(events)


def rules_from_dict(raw: dict[str, Any]) -> Rules:
    points = raw["points"]
    points_rules = PointsRules(tuple(points["table"]), points["fastest_lap_bonus"])

    return Rules(
        fuel=FuelRules(**raw["fuel"]),
        nitro=NitroRules(**raw["nitro"]),
        race=RaceRules(**raw["race"]),
        recovery=RecoveryRules(**raw["recovery"]),
        pickups=PickupRules(**raw["pickups"]),
        points=points_rules,
        events=build_events(raw["events"]),
    )


def load_rules(path: Path = DEFAULT_RULES_PATH) -> Rules:
    raw = json.loads(path.read_text(encoding="utf-8"))

    return rules_from_dict(raw)
