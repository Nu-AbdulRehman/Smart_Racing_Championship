from srace.engine.bus import EventBus, GameEvent, GameEventType


def make_event(kind: GameEventType, time: float = 0.0) -> GameEvent:
    return GameEvent(kind, time)


def test_subscribers_receive_events_in_publish_order():
    bus = EventBus()
    received = []
    bus.subscribe(received.append)

    kinds = [GameEventType.RACE_START, GameEventType.OIL_SPILL, GameEventType.TICK]
    for kind in kinds:
        bus.publish(make_event(kind))

    assert [event.kind for event in received] == kinds


def test_kind_filter_only_delivers_that_kind():
    bus = EventBus()
    blocked = []
    bus.subscribe(blocked.append, GameEventType.ROAD_BLOCKED)

    bus.publish(make_event(GameEventType.TICK))
    bus.publish(make_event(GameEventType.ROAD_BLOCKED))

    assert [event.kind for event in blocked] == [GameEventType.ROAD_BLOCKED]


def test_handlers_run_in_subscribe_order():
    bus = EventBus()
    calls = []

    bus.subscribe(lambda event: calls.append("first"))
    bus.subscribe(lambda event: calls.append("second"))
    bus.publish(make_event(GameEventType.TICK))

    assert calls == ["first", "second"]


def test_event_published_by_a_handler_waits_its_turn():
    bus = EventBus()
    received = []

    def react_to_block(event: GameEvent) -> None:
        bus.publish(make_event(GameEventType.REROUTE))

    bus.subscribe(react_to_block, GameEventType.ROAD_BLOCKED)
    bus.subscribe(received.append)

    bus.publish(make_event(GameEventType.ROAD_BLOCKED))

    assert [event.kind for event in received] == [
        GameEventType.ROAD_BLOCKED,
        GameEventType.REROUTE,
    ]


def test_unsubscribe_stops_delivery():
    bus = EventBus()
    received = []
    bus.subscribe(received.append)

    bus.unsubscribe(received.append)
    bus.publish(make_event(GameEventType.TICK))

    assert received == []


def test_bus_keeps_working_after_a_handler_fails():
    bus = EventBus()
    received = []

    def fail(event: GameEvent) -> None:
        raise RuntimeError("handler failed")

    bus.subscribe(fail, GameEventType.OIL_SPILL)
    bus.subscribe(received.append, GameEventType.TICK)

    try:
        bus.publish(make_event(GameEventType.OIL_SPILL))
    except RuntimeError:
        pass

    bus.publish(make_event(GameEventType.TICK))

    assert len(received) == 1
