"""GameEvent types and the publish/subscribe bus between the engine and the screens.
Subscribers always receive events in publish order, even when a handler publishes."""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class GameEventType(Enum):
    RACE_START = "race_start"
    TICK = "tick"
    RACE_FINISH = "race_finish"
    CHAMPION = "champion"

    CHECKPOINT_PASSED = "checkpoint_passed"
    CHECKPOINT_MISSED = "checkpoint_missed"
    LAP_COMPLETE = "lap_complete"
    FINAL_LAP = "final_lap"
    RACER_FINISHED = "racer_finished"

    ROAD_BLOCKED = "road_blocked"
    ROAD_CLEARED = "road_cleared"
    SHORTCUT_OPEN = "shortcut_open"
    SHORTCUT_CLOSE = "shortcut_close"
    OIL_SPILL = "oil_spill"
    OIL_CLEARED = "oil_cleared"
    SPEED_RESTRICTION = "speed_restriction"
    SPEED_RESTRICTION_END = "speed_restriction_end"
    STATION_ON = "station_on"
    STATION_OFF = "station_off"
    NITRO_SPAWN = "nitro_spawn"
    NITRO_DESPAWN = "nitro_despawn"

    NITRO_PICKUP = "nitro_pickup"
    NITRO_START = "nitro_start"
    NITRO_END = "nitro_end"
    REFUEL_START = "refuel_start"
    REFUEL_END = "refuel_end"
    FUEL_LOW = "fuel_low"
    OUT_OF_FUEL = "out_of_fuel"

    REROUTE = "reroute"
    RACER_WAITING = "racer_waiting"
    DNF = "dnf"


@dataclass(slots=True, frozen=True)
class GameEvent:
    kind: GameEventType
    time: float
    racer_id: int | None = None
    payload: dict[str, Any] = field(default_factory=dict)


Handler = Callable[[GameEvent], None]


class EventBus:
    """Handlers for one kind run before handlers for every kind, each in subscribe order.
    Events published from inside a handler wait until the current event is delivered."""

    def __init__(self) -> None:
        self.handlers_by_kind: dict[GameEventType, list[Handler]] = {}
        self.handlers_for_all: list[Handler] = []

        self.pending: deque[GameEvent] = deque()
        self.is_delivering = False

    def subscribe(self, handler: Handler, kind: GameEventType | None = None) -> None:
        if kind is None:
            self.handlers_for_all.append(handler)
            return

        self.handlers_by_kind.setdefault(kind, []).append(handler)

    def unsubscribe(self, handler: Handler, kind: GameEventType | None = None) -> None:
        if kind is None:
            self.handlers_for_all.remove(handler)
            return

        self.handlers_by_kind[kind].remove(handler)

    def publish(self, event: GameEvent) -> None:
        self.pending.append(event)

        if self.is_delivering:
            return

        self.deliver_pending()

    def deliver_pending(self) -> None:
        self.is_delivering = True

        try:
            while self.pending:
                self.deliver(self.pending.popleft())
        finally:
            self.is_delivering = False

    def deliver(self, event: GameEvent) -> None:
        # Copy the lists so a handler can unsubscribe itself safely.
        for handler in list(self.handlers_by_kind.get(event.kind, [])):
            handler(event)

        for handler in list(self.handlers_for_all):
            handler(event)
