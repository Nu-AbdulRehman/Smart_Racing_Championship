"""Per-racer engine state, the read-only snapshot for the renderer, and race results.
Results follow the race-progress order; they are not a championship ranking."""

from dataclasses import dataclass

from srace.core.models import Racer, RaceResult, RacerStatus
from srace.core.track_io import Track
from srace.engine.driver import Driver
from srace.engine.progress import next_target, positions, race_order_key

DONE = (RacerStatus.FINISHED, RacerStatus.DNF)


@dataclass(slots=True)
class RacerSlot:
    """A racer, its driver and the engine-only state of its current stop or edge."""

    racer: Racer
    driver: Driver
    entry_fuel: int = 0
    refuel_until: float = 0.0
    refuel_amount: int = 0
    is_fuel_low: bool = False
    is_nitro_on: bool = False
    wait_reason: str = ""


@dataclass(slots=True, frozen=True)
class RacerSnapshot:
    racer_id: int
    name: str
    is_player: bool
    vertex_id: int
    edge_id: int | None
    edge_progress: float
    fuel: int
    nitro_charges: int
    is_nitro_on: bool
    laps_done: int
    checkpoints_done: int
    next_target: int
    status: RacerStatus
    position: int
    total_time: float


@dataclass(slots=True, frozen=True)
class RaceSnapshot:
    """Read-only view of the race that the renderer draws from."""

    time: float
    tick: int
    is_finished: bool
    racers: tuple[RacerSnapshot, ...] = ()


def slot_racer_id(slot: RacerSlot) -> int:
    return slot.racer.racer_id


def racer_snapshot(slot: RacerSlot, position: int, track: Track) -> RacerSnapshot:
    racer = slot.racer

    return RacerSnapshot(
        racer_id=racer.racer_id,
        name=racer.name,
        is_player=racer.is_player,
        vertex_id=racer.current_vertex,
        edge_id=racer.edge_id,
        edge_progress=racer.edge_progress,
        fuel=racer.fuel,
        nitro_charges=racer.nitro_charges,
        is_nitro_on=slot.is_nitro_on,
        laps_done=racer.laps_done,
        checkpoints_done=racer.checkpoints_done,
        next_target=next_target(racer, track),
        status=racer.status,
        position=position,
        total_time=racer.total_time,
    )


def make_snapshot(
    time: float, tick: int, is_finished: bool, slots: list[RacerSlot], track: Track
) -> RaceSnapshot:
    racers = []
    for slot in slots:
        racers.append(slot.racer)

    places = positions(racers)
    snapshots = []
    for slot in slots:
        snapshots.append(racer_snapshot(slot, places[slot.racer.racer_id], track))

    return RaceSnapshot(time, tick, is_finished, tuple(snapshots))


def build_results(slots: list[RacerSlot], track: Track) -> list[RaceResult]:
    """Finishers by finish time, then everyone else by laps, checkpoints, time, racer id."""
    racers = []
    for slot in slots:
        racers.append(slot.racer)

    results = []
    for position, racer in enumerate(sorted(racers, key=race_order_key), start=1):
        is_finished = racer.status == RacerStatus.FINISHED
        finish_time = racer.total_time if is_finished else None

        result = RaceResult(
            racer.racer_id,
            track.name,
            position,
            finish_time,
            racer.laps_done,
            racer.checkpoints_done,
            racer.fastest_lap,
        )
        result.is_dnf = racer.status == RacerStatus.DNF
        results.append(result)

    return results
