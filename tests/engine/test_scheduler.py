from dataclasses import replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from srace.core.effects import EffectResolver
from srace.core.graph import EdgeStatus
from srace.core.instrumentation import Counters
from srace.core.rules import load_rules
from srace.engine.bus import EventBus, GameEventType
from srace.engine.scheduler import EventScheduler, event_from_script
from tests.engine.scheduler_helpers import small_graph

RULES = load_rules()


def make_scheduler(counters: Counters | None = None) -> tuple:
    graph = small_graph()
    bus = EventBus()
    published = []
    bus.subscribe(published.append)

    scheduler = EventScheduler(RULES, EffectResolver(graph), bus, counters=counters)

    return scheduler, graph, published


def entry(time: float, kind: str, target: int, action: str = "start", value=None) -> dict:
    raw = {"time": time, "kind": kind, "target": target, "action": action}
    if value is not None:
        raw["value"] = value

    return raw


def kinds(published: list) -> list:
    result = []
    for event in published:
        result.append(event.kind)

    return result


def test_script_entry_becomes_event_with_rule_priority():
    event = event_from_script(entry(60.0, "oil_spill", 2), RULES)

    assert event.priority == 3
    assert event.duration == 20.0
    assert event.value == 2.0


def test_bad_script_entries_raise():
    with pytest.raises(ValueError):
        event_from_script(entry(1.0, "oil_spill", 2, action="explode"), RULES)

    with pytest.raises(ValueError):
        event_from_script(entry(1.0, "meteor", 2), RULES)


def test_speed_restriction_without_value_uses_the_rules_default():
    event = event_from_script(entry(1.0, "speed_restriction", 2), RULES)
    assert event.value == RULES.event("speed_restriction").default_value

    events = dict(RULES.events)
    events["speed_restriction"] = replace(events["speed_restriction"], default_value=None)
    with pytest.raises(ValueError):
        event_from_script(entry(1.0, "speed_restriction", 2), replace(RULES, events=events))


def test_nothing_due_before_trigger_time():
    scheduler, _, published = make_scheduler()
    scheduler.schedule_script([entry(5.0, "oil_spill", 1)])

    batch = scheduler.process_due(4.9)

    assert batch.applied == []
    assert published == []

    # The oil spill and its own expiry are both queued.
    assert scheduler.pending_count() == 2


def test_blockage_blocks_until_end_event():
    scheduler, graph, published = make_scheduler()
    scheduler.schedule_script(
        [entry(1.0, "road_blockage", 2), entry(9.0, "road_blockage", 2, "end")]
    )

    scheduler.process_due(1.0)
    assert graph.edges[2].status == EdgeStatus.BLOCKED

    scheduler.process_due(100.0)
    assert graph.edges[2].status == EdgeStatus.OPEN
    assert kinds(published) == [GameEventType.ROAD_BLOCKED, GameEventType.ROAD_CLEARED]


def test_temporary_event_expires_after_its_duration():
    scheduler, graph, published = make_scheduler()
    scheduler.schedule_script([entry(2.0, "oil_spill", 1, value=1.5)])

    scheduler.process_due(2.0)
    assert graph.effective(graph.edges[1]).has_oil
    assert published[0].payload == {
        "event_id": 0,
        "name": "oil_spill",
        "edge_id": 1,
        "value": 1.5,
        "duration": 20.0,
    }

    scheduler.process_due(21.9)
    assert graph.effective(graph.edges[1]).has_oil

    scheduler.process_due(22.0)
    assert not graph.effective(graph.edges[1]).has_oil
    assert kinds(published) == [GameEventType.OIL_SPILL, GameEventType.OIL_CLEARED]


def test_simultaneous_events_apply_in_priority_order():
    scheduler, _, published = make_scheduler()
    scheduler.schedule_script(
        [
            entry(3.0, "speed_restriction", 1, value=20.0),
            entry(3.0, "oil_spill", 2),
            entry(3.0, "road_blockage", 3),
        ]
    )

    batch = scheduler.process_due(3.0)

    expected = [
        GameEventType.ROAD_BLOCKED,
        GameEventType.OIL_SPILL,
        GameEventType.SPEED_RESTRICTION,
    ]
    assert kinds(published) == expected
    assert [event.target for event in batch.applied] == [3, 2, 1]


def test_equal_time_and_priority_keep_insertion_order():
    scheduler, _, _ = make_scheduler()
    ids = scheduler.schedule_script(
        [entry(1.0, "oil_spill", 3), entry(1.0, "oil_spill", 1), entry(1.0, "oil_spill", 2)]
    )

    batch = scheduler.process_due(1.0)

    assert [event.event_id for event in batch.applied] == ids


def test_one_batch_lists_each_touched_target_once():
    scheduler, _, _ = make_scheduler()
    scheduler.schedule_script(
        [
            entry(1.0, "oil_spill", 2),
            entry(1.0, "speed_restriction", 2, value=30.0),
            entry(1.0, "station_availability", 10, "off"),
        ]
    )

    batch = scheduler.process_due(1.0)

    assert batch.touched_edges == [2]
    assert batch.touched_vertices == [10]
    assert batch.has_changes()


def test_cancel_pending_event_and_its_expiry():
    scheduler, graph, published = make_scheduler()
    [event_id] = scheduler.schedule_script([entry(5.0, "oil_spill", 1)])

    assert scheduler.cancel(event_id) is True
    assert scheduler.cancel(event_id) is False

    scheduler.process_due(100.0)
    assert published == []
    assert not graph.effective(graph.edges[1]).has_oil


def test_cancel_applied_event_removes_effect_now():
    scheduler, graph, published = make_scheduler()
    [event_id] = scheduler.schedule_script([entry(1.0, "nitro_booster", 11, "spawn")])

    scheduler.process_due(1.0)
    assert graph.vertices[11].active is True

    assert scheduler.cancel(event_id) is True
    assert graph.vertices[11].active is False

    scheduler.process_due(100.0)
    assert kinds(published) == [GameEventType.NITRO_SPAWN]


def test_missing_or_wrong_target_is_rejected_without_crashing():
    scheduler, _, _ = make_scheduler()

    ids = scheduler.schedule_script(
        [
            entry(1.0, "oil_spill", 99),
            entry(1.0, "station_availability", 11, "off"),
            entry(1.0, "shortcut_toggle", 1, "close"),
        ]
    )

    assert ids == [None, None, None]
    reasons = [reason for _, reason in scheduler.rejected]
    assert reasons == [
        "no edge 99 for oil_spill",
        "vertex 11 is not a fuel_station",
        "edge 1 is not a shortcut",
    ]
    assert scheduler.pending_count() == 0


def test_overlapping_oil_and_restriction_expire_separately():
    scheduler, graph, _ = make_scheduler()
    scheduler.schedule_script(
        [entry(0.0, "oil_spill", 2, value=2.0), entry(10.0, "speed_restriction", 2, value=25.0)]
    )

    scheduler.process_due(10.0)
    state = graph.effective(graph.edges[2])
    assert (state.difficulty, state.speed_cap) == (4.0, 25.0)

    scheduler.process_due(20.0)
    state = graph.effective(graph.edges[2])
    assert (state.difficulty, state.speed_cap) == (2.0, 25.0)

    scheduler.process_due(25.0)
    assert graph.edges[2].status == EdgeStatus.OPEN


def test_shortcut_close_and_open_do_not_clear_a_road_block():
    scheduler, graph, published = make_scheduler()
    scheduler.schedule_script(
        [
            entry(1.0, "road_blockage", 3),
            entry(2.0, "shortcut_toggle", 3, "close"),
            entry(3.0, "shortcut_toggle", 3, "open"),
        ]
    )

    scheduler.process_due(3.0)

    assert graph.edges[3].status == EdgeStatus.BLOCKED
    assert kinds(published)[1:] == [GameEventType.SHORTCUT_CLOSE, GameEventType.SHORTCUT_OPEN]


def test_station_switches_back_after_duration():
    scheduler, graph, published = make_scheduler()
    scheduler.schedule_script([entry(0.0, "station_availability", 10, "off")])

    scheduler.process_due(0.0)
    assert graph.vertices[10].active is False

    scheduler.process_due(30.0)
    assert graph.vertices[10].active is True
    assert kinds(published) == [GameEventType.STATION_OFF, GameEventType.STATION_ON]


def test_heap_work_is_counted():
    counters = Counters()
    scheduler, _, _ = make_scheduler(counters)

    scheduler.schedule_script([entry(1.0, "oil_spill", edge_id) for edge_id in (1, 2, 3)])
    scheduler.process_due(1.0)

    assert counters.get("heap_push") == 6
    assert counters.get("heap_pop") == 3


SCRIPT_CHOICES = [
    ("road_blockage", "start"),
    ("road_blockage", "end"),
    ("shortcut_toggle", "close"),
    ("oil_spill", "start"),
]

random_scripts = st.lists(
    st.tuples(st.sampled_from(SCRIPT_CHOICES), st.integers(0, 5)),
    max_size=40,
)


@given(random_scripts)
def test_applied_order_equals_sorting_by_time_priority_sequence(specs: list):
    scheduler, _, _ = make_scheduler()

    for (kind, action), whole_seconds in specs:
        scheduler.schedule_script([entry(float(whole_seconds), kind, 3, action)])

    applied = scheduler.process_due(1000.0).applied
    keys = [(event.trigger_time, event.priority, event.insertion_sequence) for event in applied]

    assert keys == sorted(keys)
    assert scheduler.pending_count() == 0
