"""Championship scoring: race points, the fastest-lap bonus, entries and standings.
Standings are ranked by the graded sorts and top-k with the one championship comparator."""

import json
from dataclasses import replace
from pathlib import Path

from srace.algorithms.sorting import heap_sort, merge_sort, quick_sort
from srace.algorithms.topk import top_k_sized_heap
from srace.core.comparator import ChampionshipComparator
from srace.core.instrumentation import Counters, Tracer
from srace.core.models import ChampionshipEntry, Racer, RaceResult
from srace.core.rules import PointsRules, Rules
from srace.core.track_io import Track, load_track
from srace.engine.bus import EventBus, GameEvent, GameEventType
from srace.engine.headless import run_race

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CHAMPIONSHIP_PATH = PROJECT_ROOT / "config" / "championship.json"
TRACKS_DIR = PROJECT_ROOT / "data" / "tracks"

SORTS = {"merge": merge_sort, "quick": quick_sort, "heap": heap_sort}


def championship_tracks(path: Path = CHAMPIONSHIP_PATH) -> list[Track]:
    """The circuits in championship order, from config/championship.json."""
    names = json.loads(path.read_text(encoding="utf-8"))["circuits"]

    tracks = []
    for name in names:
        tracks.append(load_track(TRACKS_DIR / f"circuit_{name}.json"))

    return tracks


def position_points(position: int, points: PointsRules) -> int:
    if position > len(points.table):
        return 0

    return points.table[position - 1]


def fastest_lap_holder(results: list[RaceResult]) -> RaceResult | None:
    """The quickest lap of the race; an exact tie goes to the lower racer id."""
    holder = None

    for result in results:
        if result.fastest_lap is None:
            continue

        if holder is None or is_quicker(result, holder):
            holder = result

    return holder


def is_quicker(result: RaceResult, holder: RaceResult) -> bool:
    if result.fastest_lap != holder.fastest_lap:
        return result.fastest_lap < holder.fastest_lap

    return result.racer_id < holder.racer_id


def score_race(results: list[RaceResult], points: PointsRules) -> None:
    """Sets each result's points: the table by position, plus the fastest-lap bonus."""
    for result in results:
        result.points = position_points(result.position, points)

    holder = fastest_lap_holder(results)
    if holder is not None:
        holder.points += points.fastest_lap_bonus


def add_result(entry: ChampionshipEntry, result: RaceResult) -> None:
    entry.points += result.points
    entry.position_sum += result.position
    entry.races += 1

    if result.position == 1 and not result.is_dnf:
        entry.wins += 1

    lap = result.fastest_lap
    if lap is not None and (entry.fastest_lap is None or lap < entry.fastest_lap):
        entry.fastest_lap = lap


class Championship:
    def __init__(self, rules: Rules, racers: list[Racer], bus: EventBus | None = None) -> None:
        self.points = rules.points
        self.bus = bus
        self.rounds: list[list[RaceResult]] = []

        self.entries: list[ChampionshipEntry] = []
        for racer in racers:
            self.entries.append(ChampionshipEntry(racer.racer_id, racer.name))

    def entry(self, racer_id: int) -> ChampionshipEntry:
        for entry in self.entries:
            if entry.racer_id == racer_id:
                return entry

        raise KeyError(f"racer {racer_id} is not in the championship")

    def record_race(self, results: list[RaceResult]) -> None:
        score_race(results, self.points)

        for result in results:
            add_result(self.entry(result.racer_id), result)

        self.rounds.append(results)

    def standings(
        self, method: str = "merge", counters: Counters | None = None, tracer: Tracer | None = None
    ) -> list[ChampionshipEntry]:
        """Entries best first, ranked by the chosen sort: "merge", "quick" or "heap"."""
        return SORTS[method](self.entries, ChampionshipComparator(), counters, tracer)

    def top_k(self, k: int, counters: Counters | None = None) -> list[ChampionshipEntry]:
        return top_k_sized_heap(self.entries, k, ChampionshipComparator(), counters)

    def rankings_agree(self) -> bool:
        """True when all three sorts give the same order, which the total order guarantees."""
        expected = self.standings("merge")

        for method in SORTS:
            if self.standings(method) != expected:
                return False

        return True

    def finish(self) -> ChampionshipEntry:
        """Declares the champion: the leader after the last race."""
        champion = self.standings()[0]

        if self.bus is not None:
            event = GameEvent(
                GameEventType.CHAMPION, 0.0, champion.racer_id, {"name": champion.name}
            )
            self.bus.publish(event)

        return champion


def projected_top_k(
    championship: Championship, positions: dict[int, int], k: int
) -> list[ChampionshipEntry]:
    """Live view during a race: current points plus the points for each current position."""
    projected = []
    for entry in championship.entries:
        position = positions.get(entry.racer_id)
        extra = 0 if position is None else position_points(position, championship.points)

        projected.append(replace(entry, points=entry.points + extra))

    return top_k_sized_heap(projected, k, ChampionshipComparator())


def run_championship(
    rules: Rules, tracks: list[Track] | None = None, bus: EventBus | None = None
) -> Championship:
    """Every circuit in order with the default field, then the champion; no window needed."""
    if tracks is None:
        tracks = championship_tracks()

    championship = None
    for track in tracks:
        engine = run_race(track, rules, bus=bus)

        if championship is None:
            racers = [slot.racer for slot in engine.slots]
            championship = Championship(rules, racers, bus)

        championship.record_race(engine.results)

    championship.finish()
    return championship
