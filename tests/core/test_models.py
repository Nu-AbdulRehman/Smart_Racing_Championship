from srace.core.comparator import ChampionshipComparator
from srace.core.models import ChampionshipEntry, Event, EventKind, Racer, RacerStatus


def test_racer_starts_racing_with_empty_route():
    first = Racer(1, "Player", is_player=True)
    second = Racer(2, "Opponent")

    first.route.append(5)

    assert first.status == RacerStatus.RACING
    assert second.route == []


def test_championship_entry_works_with_comparator():
    compare = ChampionshipComparator()
    leader = ChampionshipEntry(1, "A", points=25, wins=1)
    chaser = ChampionshipEntry(2, "B", points=18)

    assert compare(leader, chaser) == -1


def test_event_kinds_match_rules_names():
    event = Event(1, EventKind.OIL_SPILL, target=3, trigger_time=10.0, priority=3, duration=20.0)

    assert event.kind.value == "oil_spill"
    assert not event.is_cancelled
