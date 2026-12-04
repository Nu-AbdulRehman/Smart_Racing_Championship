"""Checkpoints in order, laps and in-race positions.
checkpoints_done counts every checkpoint passed in the race; the lap position follows from it."""

from dataclasses import dataclass

from srace.core.models import Racer, RacerStatus
from srace.core.track_io import Track


@dataclass(slots=True, frozen=True)
class Arrival:
    """What reaching a vertex meant for the racer's progress."""

    passed_checkpoint: int | None = None
    missed_checkpoint: int | None = None
    completed_lap: bool = False


def index_in_lap(racer: Racer, track: Track) -> int:
    """How many of this lap's checkpoints are done; equal to the count means head for the line."""
    return racer.checkpoints_done - racer.laps_done * len(track.checkpoint_sequence)


def next_target(racer: Racer, track: Track) -> int:
    index = index_in_lap(racer, track)

    if index < len(track.checkpoint_sequence):
        return track.checkpoint_sequence[index]

    return track.lap_boundary_vertex


def record_arrival(racer: Racer, vertex_id: int, track: Track) -> Arrival:
    """Counts the next checkpoint or the lap line only when it is reached in order."""
    sequence = track.checkpoint_sequence
    index = index_in_lap(racer, track)

    if index < len(sequence) and vertex_id == sequence[index]:
        racer.checkpoints_done += 1
        return Arrival(passed_checkpoint=index + 1)

    if index == len(sequence) and vertex_id == track.lap_boundary_vertex:
        racer.laps_done += 1
        return Arrival(completed_lap=True)

    if vertex_id in sequence[index + 1 :]:
        return Arrival(missed_checkpoint=index + 1)

    return Arrival()


def race_order_key(racer: Racer) -> tuple:
    """Finished cars first by finish time; then laps, checkpoints, elapsed time, racer id."""
    if racer.status == RacerStatus.FINISHED:
        return (0, racer.total_time, 0, 0, racer.racer_id)

    return (1, -racer.laps_done, -racer.checkpoints_done, racer.total_time, racer.racer_id)


def positions(racers: list[Racer]) -> dict[int, int]:
    """Racer id to in-race position, 1 = leading. Not a championship ranking."""
    ranked = sorted(racers, key=race_order_key)
    result = {}

    for place, racer in enumerate(ranked, start=1):
        result[racer.racer_id] = place

    return result
