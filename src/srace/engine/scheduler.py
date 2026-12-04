"""Race event scheduler on MinHeap: apply, expire and cancel road and station events.
Heap key is (trigger_time, priority, insertion_sequence), so equal events run in one order."""

from dataclasses import dataclass, field, replace
from typing import Any

from srace.algorithms.heap import HeapHandle, MinHeap
from srace.core.effects import ActiveEffect, EffectKind, EffectResolver, Target
from srace.core.graph import VertexType
from srace.core.instrumentation import Counters, Tracer
from srace.core.models import Event, EventKind
from srace.core.rules import Rules
from srace.engine.bus import EventBus, GameEvent, GameEventType

EDGE_EVENTS = (
    EventKind.ROAD_BLOCKAGE,
    EventKind.SHORTCUT_TOGGLE,
    EventKind.OIL_SPILL,
    EventKind.SPEED_RESTRICTION,
)

# These carry an amount (oil penalty, speed cap); the others carry an on / off switch.
AMOUNT_EVENTS = (EventKind.OIL_SPILL, EventKind.SPEED_RESTRICTION)

VERTEX_TYPE_NEEDED = {
    EventKind.STATION_AVAILABILITY: VertexType.FUEL_STATION,
    EventKind.NITRO_BOOSTER: VertexType.NITRO_PICKUP,
}

EFFECT_OF = {
    EventKind.ROAD_BLOCKAGE: EffectKind.BLOCK,
    EventKind.OIL_SPILL: EffectKind.OIL,
    EventKind.SPEED_RESTRICTION: EffectKind.SPEED_CAP,
    EventKind.STATION_AVAILABILITY: EffectKind.STATION,
    EventKind.NITRO_BOOSTER: EffectKind.NITRO,
}

# Signal published when an event switches something on, and when it switches it off.
SIGNALS = {
    EventKind.ROAD_BLOCKAGE: (GameEventType.ROAD_BLOCKED, GameEventType.ROAD_CLEARED),
    EventKind.SHORTCUT_TOGGLE: (GameEventType.SHORTCUT_OPEN, GameEventType.SHORTCUT_CLOSE),
    EventKind.OIL_SPILL: (GameEventType.OIL_SPILL, GameEventType.OIL_CLEARED),
    EventKind.SPEED_RESTRICTION: (
        GameEventType.SPEED_RESTRICTION,
        GameEventType.SPEED_RESTRICTION_END,
    ),
    EventKind.STATION_AVAILABILITY: (GameEventType.STATION_ON, GameEventType.STATION_OFF),
    EventKind.NITRO_BOOSTER: (GameEventType.NITRO_SPAWN, GameEventType.NITRO_DESPAWN),
}

SCRIPT_ACTIONS = {
    "start": True,
    "end": False,
    "open": True,
    "close": False,
    "on": True,
    "off": False,
    "spawn": True,
}


@dataclass(slots=True)
class AppliedBatch:
    """Everything one process_due call changed, so the engine re-plans routes once."""

    applied: list[Event] = field(default_factory=list)
    touched_edges: list[int] = field(default_factory=list)
    touched_vertices: list[int] = field(default_factory=list)

    def has_changes(self) -> bool:
        return len(self.applied) > 0

    def touch(self, target: Target) -> None:
        kind, target_id = target
        touched = self.touched_edges if kind == "edge" else self.touched_vertices

        if target_id not in touched:
            touched.append(target_id)


def heap_key(event: Event) -> tuple[float, int, int]:
    return (event.trigger_time, event.priority, event.insertion_sequence)


def target_of(event: Event) -> Target:
    if event.kind in EDGE_EVENTS:
        return ("edge", event.target)

    return ("vertex", event.target)


def is_switch_on(event: Event) -> bool:
    if event.kind in AMOUNT_EVENTS:
        return True

    return bool(event.value)


def clears_road_block(event: Event) -> bool:
    return event.kind == EventKind.ROAD_BLOCKAGE and not event.value


def event_from_script(raw: dict[str, Any], rules: Rules) -> Event:
    """One event_script entry from a track file: time, kind, target, action, optional value."""
    kind = EventKind(raw["kind"])
    rule = rules.event(kind.value)
    action = raw.get("action", "start")

    if action not in SCRIPT_ACTIONS:
        raise ValueError(f"unknown action {action!r} for {kind.value}")

    value = SCRIPT_ACTIONS[action]
    if kind in AMOUNT_EVENTS:
        value = raw.get("value", rule.default_value)

    if value is None:
        raise ValueError(f"{kind.value} needs a value")

    duration = raw.get("duration", rule.duration)

    return Event(-1, kind, raw["target"], float(raw["time"]), rule.priority, duration, value)


class EventScheduler:
    def __init__(
        self,
        rules: Rules,
        resolver: EffectResolver,
        bus: EventBus,
        counters: Counters | None = None,
        tracer: Tracer | None = None,
    ) -> None:
        self.rules = rules
        self.resolver = resolver
        self.graph = resolver.graph
        self.bus = bus

        self.heap = MinHeap(key=heap_key, counters=counters, tracer=tracer)
        self.handles: dict[int, HeapHandle] = {}
        self.expiry_of: dict[int, int] = {}
        self.original_of: dict[int, int] = {}
        self.effect_targets: dict[int, Target] = {}

        self.next_id = 0
        self.rejected: list[tuple[Event, str]] = []

    def pending_count(self) -> int:
        return len(self.heap)

    def schedule_script(self, entries: list[dict[str, Any]]) -> list[int | None]:
        event_ids = []

        for raw in entries:
            event_ids.append(self.schedule(event_from_script(raw, self.rules)))

        return event_ids

    def schedule(self, event: Event) -> int | None:
        """Queue an event; a temporary one also queues its own expiry now.
        Returns the event id, or None if the target is missing or the wrong type. O(log n)."""
        problem = self.target_problem(event)
        if problem is not None:
            self.rejected.append((event, problem))
            return None

        rule = self.rules.event(event.kind.value)
        duration = event.duration if event.duration is not None else rule.duration
        queued = self.push(replace(event, priority=rule.priority, duration=duration))

        if duration is not None and not clears_road_block(queued):
            expiry = replace(queued, trigger_time=queued.trigger_time + duration, is_expiry=True)
            expiry_id = self.push(expiry).event_id

            self.expiry_of[queued.event_id] = expiry_id
            self.original_of[expiry_id] = queued.event_id

        return queued.event_id

    def target_problem(self, event: Event) -> str | None:
        kind, target_id = target_of(event)

        if kind == "edge" and target_id not in self.graph.edges:
            return f"no edge {target_id} for {event.kind.value}"

        if kind == "vertex" and target_id not in self.graph.vertices:
            return f"no vertex {target_id} for {event.kind.value}"

        if event.kind == EventKind.SHORTCUT_TOGGLE and not self.graph.edges[target_id].is_shortcut:
            return f"edge {target_id} is not a shortcut"

        needed = VERTEX_TYPE_NEEDED.get(event.kind)
        if needed is not None and self.graph.vertices[target_id].type != needed:
            return f"vertex {target_id} is not a {needed.value}"

        return None

    def push(self, event: Event) -> Event:
        event.event_id = self.next_id
        event.insertion_sequence = self.next_id
        self.next_id += 1

        self.handles[event.event_id] = self.heap.push(event)

        return event

    def process_due(self, now: float) -> AppliedBatch:
        """Apply every event with trigger_time <= now in heap order, then report the changes."""
        batch = AppliedBatch()

        while not self.heap.is_empty() and self.heap.peek().trigger_time <= now:
            event = self.heap.pop()
            self.handles.pop(event.event_id, None)

            self.apply(event)
            batch.applied.append(event)
            batch.touch(target_of(event))

        return batch

    def apply(self, event: Event) -> None:
        if event.is_expiry:
            self.end_effect(self.original_of.pop(event.event_id))
        elif event.kind == EventKind.SHORTCUT_TOGGLE:
            self.resolver.set_base_open(event.target, bool(event.value))
        elif clears_road_block(event):
            self.clear_road_blocks(event)
        else:
            self.start_effect(event)

        self.publish(event)

    def clear_road_blocks(self, event: Event) -> None:
        source = EventKind.ROAD_BLOCKAGE.value
        removed = self.resolver.remove_by_source(target_of(event), EffectKind.BLOCK, source)

        for effect in removed:
            self.effect_targets.pop(effect.effect_id, None)

    def start_effect(self, event: Event) -> None:
        expires_at = None
        if event.event_id in self.expiry_of:
            expires_at = event.trigger_time + event.duration

        amount = float(event.value)
        effect = ActiveEffect(
            event.event_id, EFFECT_OF[event.kind], amount, expires_at, event.kind.value
        )

        self.resolver.add(target_of(event), effect)
        self.effect_targets[event.event_id] = target_of(event)

    def end_effect(self, event_id: int) -> None:
        target = self.effect_targets.pop(event_id, None)
        self.expiry_of.pop(event_id, None)

        if target is not None:
            self.resolver.remove(target, event_id)

    def publish(self, event: Event) -> None:
        on_signal, off_signal = SIGNALS[event.kind]
        is_on = is_switch_on(event) != event.is_expiry
        signal = on_signal if is_on else off_signal

        self.bus.publish(GameEvent(signal, event.trigger_time, payload=self.payload(event)))

    def payload(self, event: Event) -> dict[str, Any]:
        kind, target_id = target_of(event)
        payload = {"event_id": event.event_id, "name": event.kind.value, f"{kind}_id": target_id}

        if event.kind in AMOUNT_EVENTS:
            payload["value"] = event.value

        if not event.is_expiry and event.event_id in self.expiry_of:
            payload["duration"] = event.duration

        return payload

    def cancel(self, event_id: int) -> bool:
        """Cancel a queued event, or end an applied one early, plus its expiry.
        Returns False if there was nothing left to cancel. Time O(1) plus the effect removal."""
        handle = self.handles.pop(event_id, None)
        expiry_id = self.expiry_of.get(event_id)

        expiry_handle = self.handles.pop(expiry_id, None) if expiry_id is not None else None
        if expiry_handle is not None:
            self.heap.cancel(expiry_handle)
            self.original_of.pop(expiry_id, None)

        if handle is not None:
            self.expiry_of.pop(event_id, None)
            handle.item.is_cancelled = True
            return self.heap.cancel(handle)

        if event_id in self.effect_targets:
            self.end_effect(event_id)
            return True

        return False
