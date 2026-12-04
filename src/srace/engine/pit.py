"""Refuel stops, the low-fuel warning, nitro and nitro pickups during a race.
The engine calls these at fixed points of a tick; each one publishes its own bus event."""

import math
from collections.abc import Callable

from srace.core.effects import EffectKind, EffectResolver
from srace.core.graph import Graph, VertexType
from srace.core.models import RacerStatus
from srace.core.rules import Rules
from srace.engine import resources
from srace.engine.bus import GameEventType
from srace.engine.driver import RaceView
from srace.engine.race_state import RacerSlot
from srace.engine.scheduler import EventScheduler

Publish = Callable[..., None]


class PitCrew:
    def __init__(
        self,
        rules: Rules,
        graph: Graph,
        resolver: EffectResolver,
        scheduler: EventScheduler,
        publish: Publish,
    ) -> None:
        self.rules = rules
        self.graph = graph
        self.resolver = resolver
        self.scheduler = scheduler
        self.publish = publish

    def offer_refuel(self, slot: RacerSlot, race: RaceView) -> None:
        """At an open station, ask the driver how much to buy."""
        racer = slot.racer
        if not resources.is_open_station(self.graph, racer.current_vertex):
            return

        wanted = slot.driver.want_refuel(race, racer)
        amount = min(wanted, resources.fill_amount(racer, self.rules))

        if amount > 0:
            self.start_refuel(slot, amount, race.time)

    def start_refuel(self, slot: RacerSlot, amount: int, now: float) -> None:
        slot.racer.status = RacerStatus.REFUELLING
        slot.refuel_until = now + self.rules.fuel.stop_time
        slot.refuel_amount = amount

        here = slot.racer.current_vertex
        self.publish(GameEventType.REFUEL_START, slot.racer.racer_id, amount=amount, vertex_id=here)

    def finish_refuel(self, slot: RacerSlot) -> None:
        racer = slot.racer
        racer.fuel += slot.refuel_amount
        racer.status = RacerStatus.RACING

        slot.refuel_amount = 0
        self.check_fuel_low(slot)
        self.publish(GameEventType.REFUEL_END, racer.racer_id, fuel=racer.fuel)

    def check_fuel_low(self, slot: RacerSlot) -> None:
        """FUEL_LOW fires once each time the tank drops below the threshold."""
        is_low = resources.is_fuel_low(slot.racer, self.rules)

        if is_low and not slot.is_fuel_low:
            self.publish(GameEventType.FUEL_LOW, slot.racer.racer_id, fuel=slot.racer.fuel)

        slot.is_fuel_low = is_low

    def wants_new_nitro(self, slot: RacerSlot, race: RaceView) -> bool:
        if not resources.can_use_nitro(slot.racer, race.time):
            return False

        return slot.driver.wants_nitro(race, slot.racer)

    def start_nitro(self, slot: RacerSlot, now: float) -> None:
        racer = slot.racer
        resources.start_nitro(racer, now, self.rules)
        slot.is_nitro_on = True

        self.publish(GameEventType.NITRO_START, racer.racer_id, charges=racer.nitro_charges)

    def request_nitro(self, slot: RacerSlot, now: float) -> bool:
        """Starts nitro at once. On a road, the rest of that road costs the nitro rate."""
        racer = slot.racer
        if racer.status != RacerStatus.RACING or not resources.can_use_nitro(racer, now):
            return False

        extra = self.nitro_surcharge(slot)
        if racer.fuel < slot.entry_fuel + extra:
            return False

        slot.entry_fuel += extra
        self.start_nitro(slot, now)

        return True

    def nitro_surcharge(self, slot: RacerSlot) -> int:
        racer = slot.racer
        if racer.edge_id is None:
            return 0

        edge = self.graph.edges[racer.edge_id]
        state = self.graph.effective(edge)
        normal = resources.edge_fuel(edge, state, self.rules, False)
        boosted = resources.edge_fuel(edge, state, self.rules, True)

        return math.ceil((boosted - normal) * (1.0 - racer.edge_progress))

    def check_nitro_end(self, slot: RacerSlot, now: float) -> None:
        if slot.is_nitro_on and now >= slot.racer.nitro_active_until:
            slot.is_nitro_on = False
            self.publish(GameEventType.NITRO_END, slot.racer.racer_id)

    def collect_nitro(self, slot: RacerSlot) -> None:
        """An active pickup gives one charge and goes dark until a new booster event."""
        here = slot.racer.current_vertex
        vertex = self.graph.vertices[here]

        if vertex.type != VertexType.NITRO_PICKUP or not vertex.active:
            return

        if not resources.add_nitro_charge(slot.racer, self.rules):
            return

        for effect in self.resolver.store.active(("vertex", here)):
            if effect.kind == EffectKind.NITRO:
                self.scheduler.cancel(effect.effect_id)

        self.resolver.set_base_active(here, False)

        charges = slot.racer.nitro_charges
        self.publish(
            GameEventType.NITRO_PICKUP, slot.racer.racer_id, vertex_id=here, charges=charges
        )
