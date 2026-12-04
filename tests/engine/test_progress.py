from srace.core.models import Racer, RacerStatus
from srace.engine.progress import next_target, positions, record_arrival
from tests.engine.race_helpers import tiny_track

TRACK = tiny_track()


def test_checkpoints_count_only_in_order_and_then_the_lap_line():
    racer = Racer(0, "Solo")

    assert record_arrival(racer, 2, TRACK).missed_checkpoint == 1
    assert record_arrival(racer, 1, TRACK).passed_checkpoint == 1
    assert record_arrival(racer, 0, TRACK).completed_lap is False

    assert record_arrival(racer, 2, TRACK).passed_checkpoint == 2
    assert next_target(racer, TRACK) == TRACK.lap_boundary_vertex

    assert record_arrival(racer, 0, TRACK).completed_lap is True
    assert (racer.laps_done, racer.checkpoints_done, next_target(racer, TRACK)) == (1, 2, 1)


def test_positions_put_finishers_first_then_progress_then_id():
    finished = Racer(3, "C", status=RacerStatus.FINISHED, laps_done=2, total_time=50.0)
    ahead = Racer(1, "A", laps_done=1, checkpoints_done=3)
    behind = Racer(0, "B", laps_done=1, checkpoints_done=2)
    tied = Racer(2, "D", laps_done=1, checkpoints_done=2)

    assert positions([behind, ahead, tied, finished]) == {3: 1, 1: 2, 0: 3, 2: 4}
