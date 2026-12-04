"""What the Racing HUD shows, read from the engine, and the refuel prompt's state.
Nothing here draws; the HUD and overlays draw what these return."""

import math

from srace.core.models import RacerStatus
from srace.engine.player import PlayerDriver, decision_vertex
from srace.engine.progress import index_in_lap
from srace.engine.race import RaceEngine
from srace.engine.race_state import RacerSnapshot, RaceSnapshot
from srace.engine.resources import fill_amount, is_open_station
from srace.ui.hud import HudState, StandingRow
from srace.ui.race_view import CarPose

NOTES = {
    RacerStatus.DNF: "DNF",
    RacerStatus.FINISHED: "FIN",
    RacerStatus.REFUELLING: "PIT",
    RacerStatus.WAITING: "WAIT",
}


def standing_rows(racers: tuple[RacerSnapshot, ...]) -> tuple[StandingRow, ...]:
    rows = []
    for racer in sorted(racers, key=snapshot_position):
        note = NOTES.get(racer.status, "")
        rows.append(StandingRow(racer.position, racer.name, racer.is_player, note))

    return tuple(rows)


def snapshot_position(racer: RacerSnapshot) -> int:
    return racer.position


def next_label(engine: RaceEngine, racer_id: int) -> str:
    racer = engine.slot_of(racer_id).racer
    count = len(engine.track.checkpoint_sequence)
    index = index_in_lap(racer, engine.track)

    if index >= count:
        return "LAP LINE"

    return f"CP {index + 1}/{count}"


def nitro_seconds_left(engine: RaceEngine) -> float:
    slot = engine.slot_of(0)
    if not slot.is_nitro_on:
        return 0.0

    return max(0.0, slot.racer.nitro_active_until - engine.time)


def hud_state(
    engine: RaceEngine, snapshot: RaceSnapshot, pose: CarPose, preset: str, missed, hint: str
) -> HudState:
    slot = engine.slot_of(0)
    racer = slot.racer
    player = snapshot.racers[0]

    target = engine.graph.vertices[player.next_target]
    rules = engine.rules

    return HudState(
        position=player.position,
        racer_count=len(snapshot.racers),
        lap=min(racer.laps_done + 1, engine.track.laps),
        laps=engine.track.laps,
        preset=preset,
        race_time=engine.time,
        best_lap=racer.fastest_lap,
        fuel=racer.fuel,
        max_fuel=rules.fuel.max_fuel,
        is_fuel_low=slot.is_fuel_low,
        nitro_charges=racer.nitro_charges,
        max_charges=rules.nitro.max_charges,
        nitro_left=nitro_seconds_left(engine),
        next_label=next_label(engine, 0),
        next_distance=math.dist((pose.x, pose.y), (target.x, target.y)),
        missed=missed,
        standings=standing_rows(snapshot.racers),
        hint=hint,
    )


class RefuelPrompt:
    """Opens when the player starts down a road into an open station, pre-filled by the DP."""

    def __init__(self, step: int) -> None:
        self.step = step
        self.edge_id: int | None = None
        self.amount = 0
        self.recommended = 0
        self.is_accepted = False

    @property
    def is_open(self) -> bool:
        return self.edge_id is not None

    def update(self, engine: RaceEngine, player: PlayerDriver) -> None:
        racer = engine.slot_of(0).racer
        is_heading_in = racer.edge_id is not None and is_open_station(
            engine.graph, decision_vertex(engine.graph, racer)
        )

        if not is_heading_in:
            self.edge_id = None
            return

        if racer.edge_id != self.edge_id:
            self.edge_id = racer.edge_id
            self.recommended = player.recommended_refuel(engine, racer)
            self.amount = self.recommended
            self.is_accepted = False

    def accept(self, player: PlayerDriver) -> None:
        if not self.is_open:
            return

        player.request_refuel(self.amount)
        self.is_accepted = True

    def adjust(self, engine: RaceEngine, direction: int) -> None:
        """Steps the amount within what the tank will hold on arrival and the purchase cap."""
        if not self.is_open or self.is_accepted:
            return

        slot = engine.slot_of(0)
        most = fill_amount(slot.racer, engine.rules) + slot.entry_fuel
        most = min(most, engine.rules.fuel.max_purchase)

        self.amount = max(0, min(most, self.amount + direction * self.step))
