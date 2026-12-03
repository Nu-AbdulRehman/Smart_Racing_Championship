"""RaceEngine API that the screens and headless runs build on.
Only the clock and the bus work for now; motion, fuel and laps arrive in T2.5."""

from dataclasses import dataclass
from typing import Any

from srace.core.rules import Rules
from srace.engine.bus import EventBus, GameEvent, GameEventType


@dataclass(slots=True, frozen=True)
class RaceSnapshot:
    """Read-only view of the race that the renderer draws from."""

    time: float
    tick: int
    is_finished: bool
    racers: tuple[Any, ...] = ()


class RaceEngine:
    def __init__(self, rules: Rules, track: Any = None, bus: EventBus | None = None) -> None:
        self.rules = rules
        self.track = track
        self.bus = bus if bus is not None else EventBus()

        self.time = 0.0
        self.tick = 0
        self.has_started = False
        self.is_finished = False

    @property
    def fixed_dt(self) -> float:
        return 1.0 / self.rules.race.tick_rate

    def start(self) -> None:
        self.has_started = True
        self.bus.publish(GameEvent(GameEventType.RACE_START, self.time))

    def step(self, dt: float) -> None:
        """Advance the race by dt seconds of simulated time, then publish TICK."""
        if self.is_finished:
            return

        if not self.has_started:
            self.start()

        self.time += dt
        self.tick += 1

        payload = {"snapshot": self.snapshot()}
        self.bus.publish(GameEvent(GameEventType.TICK, self.time, payload=payload))

    def snapshot(self) -> RaceSnapshot:
        return RaceSnapshot(self.time, self.tick, self.is_finished)
