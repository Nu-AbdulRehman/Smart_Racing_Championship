"""Records shared by the engine, the championship and the screens.
Racer also carries runtime-only fields that the race engine updates every tick."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class RacerStatus(Enum):
    RACING = "racing"
    REFUELLING = "refuelling"
    WAITING = "waiting"
    FINISHED = "finished"
    DNF = "dnf"


class EventKind(Enum):
    """Names match the keys under "events" in config/rules.json."""

    ROAD_BLOCKAGE = "road_blockage"
    SHORTCUT_TOGGLE = "shortcut_toggle"
    OIL_SPILL = "oil_spill"
    SPEED_RESTRICTION = "speed_restriction"
    STATION_AVAILABILITY = "station_availability"
    NITRO_BOOSTER = "nitro_booster"


@dataclass(slots=True)
class Racer:
    racer_id: int
    name: str
    is_player: bool = False
    current_vertex: int = 0
    fuel: int = 0
    nitro_charges: int = 0
    laps_done: int = 0
    total_time: float = 0.0
    lap_start_time: float = 0.0
    fastest_lap: float | None = None

    edge_id: int | None = None
    edge_progress: float = 0.0
    route: list[int] = field(default_factory=list)
    checkpoints_done: int = 0
    nitro_active_until: float = 0.0
    wait_started_at: float | None = None
    status: RacerStatus = RacerStatus.RACING


@dataclass(slots=True)
class RaceResult:
    racer_id: int
    circuit: str
    position: int
    finish_time: float | None
    laps_done: int
    checkpoints_done: int
    fastest_lap: float | None
    is_dnf: bool = False
    points: int = 0


@dataclass(slots=True)
class ChampionshipEntry:
    """Fields are the ones the championship comparator reads."""

    racer_id: int
    name: str
    points: int = 0
    wins: int = 0
    position_sum: int = 0
    fastest_lap: float | None = None
    races: int = 0


@dataclass(slots=True)
class Event:
    """A scheduled race event; target is an edge id or a vertex id depending on kind.
    insertion_sequence is set by the scheduler and breaks the last tie."""

    event_id: int
    kind: EventKind
    target: int
    trigger_time: float
    priority: int
    duration: float | None = None
    value: Any = None
    is_expiry: bool = False
    insertion_sequence: int = 0
    is_cancelled: bool = False
