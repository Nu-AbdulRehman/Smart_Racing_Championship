from srace.core.rules import load_rules
from srace.engine.bus import GameEvent, GameEventType
from srace.engine.race import RaceEngine


def test_step_advances_clock_and_publishes_tick():
    engine = RaceEngine(load_rules())
    received = []
    engine.bus.subscribe(received.append)

    engine.step(engine.fixed_dt)
    engine.step(engine.fixed_dt)

    kinds = [event.kind for event in received]
    assert kinds == [GameEventType.RACE_START, GameEventType.TICK, GameEventType.TICK]

    assert engine.snapshot().tick == 2
    assert abs(engine.time - 2 / 60) < 1e-12


def test_tick_carries_a_snapshot():
    engine = RaceEngine(load_rules())
    snapshots = []

    def keep_snapshot(event: GameEvent) -> None:
        snapshots.append(event.payload["snapshot"])

    engine.bus.subscribe(keep_snapshot, GameEventType.TICK)

    engine.step(0.5)

    assert snapshots[0].time == 0.5
    assert snapshots[0].is_finished is False


def test_finished_race_does_not_advance():
    engine = RaceEngine(load_rules())
    engine.is_finished = True

    engine.step(1.0)

    assert engine.time == 0.0
