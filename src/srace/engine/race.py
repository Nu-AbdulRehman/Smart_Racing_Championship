"""RaceEngine: fixed-step race simulation that screens and headless runs share.
Each tick: apply due events, re-plan once, move every car, check the finish, publish TICK."""

from srace.algorithms.routing import RouteRequest
from srace.core.effects import EffectResolver
from srace.core.graph import Edge, VertexType
from srace.core.models import Racer, RaceResult, RacerStatus
from srace.core.rules import Rules
from srace.core.track_io import Track
from srace.engine import resources
from srace.engine.bus import EventBus, GameEvent, GameEventType
from srace.engine.driver import Driver
from srace.engine.motion import advance_on_edge, leaves_from, racer_speed
from srace.engine.pit import PitCrew
from srace.engine.progress import index_in_lap, record_arrival
from srace.engine.race_log import RaceLog
from srace.engine.race_state import (
    DONE,
    RacerSlot,
    RaceSnapshot,
    build_results,
    make_snapshot,
    slot_racer_id,
)
from srace.engine.scheduler import EventScheduler

FUEL_WAIT_REASON = "not enough fuel for this road"


class RaceEngine:
    def __init__(
        self,
        rules: Rules,
        track: Track,
        entrants: list[tuple[Racer, Driver]],
        bus: EventBus | None = None,
    ) -> None:
        self.rules = rules
        self.track = track
        self.graph = track.graph
        self.bus = bus if bus is not None else EventBus()

        self.resolver = EffectResolver(self.graph)
        self.scheduler = EventScheduler(rules, self.resolver, self.bus)
        self.scheduler.schedule_script(track.event_script)
        self.log = RaceLog()
        self.pit = PitCrew(rules, self.graph, self.resolver, self.scheduler, self.publish)

        self.slots = [RacerSlot(racer, driver) for racer, driver in entrants]
        self.slots.sort(key=slot_racer_id)
        for slot in self.slots:
            self.place_on_grid(slot.racer)

        self.time = 0.0
        self.tick = 0
        self.has_started = False
        self.is_finished = False
        self.had_events = False
        self.leader_finish_time: float | None = None
        self.finish_order: list[int] = []
        self.results: list[RaceResult] = []

    @property
    def fixed_dt(self) -> float:
        return 1.0 / self.rules.race.tick_rate

    def place_on_grid(self, racer: Racer) -> None:
        racer.current_vertex = self.track.start_vertex
        racer.fuel = self.rules.fuel.start_fuel
        racer.nitro_charges = self.rules.nitro.start_charges
        racer.status = RacerStatus.RACING

    def route_request(self, racer: Racer) -> RouteRequest:
        """Where the racer is next free to turn, and the checkpoints and laps left."""
        here = racer.current_vertex
        if racer.edge_id is not None:
            here = self.graph.edges[racer.edge_id].other(here)

        laps_left = self.track.laps - racer.laps_done
        sequence = self.track.checkpoint_sequence
        index = index_in_lap(racer, self.track)

        return RouteRequest(here, sequence, self.track.lap_boundary_vertex, index, laps_left)

    def publish(self, kind: GameEventType, racer_id: int | None = None, **payload) -> None:
        self.bus.publish(GameEvent(kind, self.time, racer_id, payload))
        self.log.add(self.time, kind.name, racer_id, **payload)

    def start(self) -> None:
        self.has_started = True
        self.publish(GameEventType.RACE_START, laps=self.track.laps)

        for slot in self.slots:
            slot.driver.prepare(self, slot.racer)

    def step(self, dt: float) -> None:
        """Advance the race by dt seconds of simulated time, then publish TICK."""
        if self.is_finished:
            return

        if not self.has_started:
            self.start()

        self.time += dt
        self.tick += 1
        self.apply_events()

        for slot in self.slots:
            self.update_slot(slot, dt)

        self.check_race_end()
        payload = {"snapshot": self.snapshot()}
        self.bus.publish(GameEvent(GameEventType.TICK, self.time, payload=payload))

    def apply_events(self) -> None:
        """All events due now, in heap order, then one re-plan per racer if its route changed."""
        batch = self.scheduler.process_due(self.time)
        self.had_events = batch.has_changes()

        for event in batch.applied:
            self.log.add(self.time, "EVENT", None, event=event.kind.value, target=event.target)

        if not self.had_events:
            return

        for slot in self.slots:
            if slot.racer.status not in DONE:
                change = slot.driver.on_changes(self, slot.racer, batch)
                if change is not None:
                    self.publish(GameEventType.REROUTE, slot.racer.racer_id, time_cost=change)

    def update_slot(self, slot: RacerSlot, dt: float) -> None:
        racer = slot.racer
        if racer.status in DONE:
            return

        racer.total_time = self.time
        self.pit.check_nitro_end(slot, self.time)

        if racer.status == RacerStatus.REFUELLING:
            if self.time < slot.refuel_until:
                return
            self.pit.finish_refuel(slot)

        if racer.status == RacerStatus.WAITING and not self.retry_after_wait(slot):
            return

        self.drive(slot, dt)

    def retry_after_wait(self, slot: RacerSlot) -> bool:
        """A waiting car re-plans only when an event fired; after the wait limit it is out."""
        racer = slot.racer
        if self.time - racer.wait_started_at >= self.rules.recovery.max_wait:
            self.give_up_waiting(slot)
            return False

        if not self.had_events and not slot.driver.wants_retry():
            return False

        self.try_depart(slot)

        return racer.status == RacerStatus.RACING

    def drive(self, slot: RacerSlot, dt: float) -> None:
        """Move along edges for dt seconds, turning at each vertex reached on the way."""
        racer = slot.racer
        remaining = dt

        # Each pass ends on an edge or at a vertex, so this bound is never the limit in play.
        for _ in range(self.graph.edge_count() + 1):
            if racer.status != RacerStatus.RACING:
                return

            if racer.edge_id is None:
                self.try_depart(slot)

            if racer.edge_id is None or racer.status != RacerStatus.RACING:
                return

            edge = self.graph.edges[racer.edge_id]
            speed = racer_speed(edge, self.graph.effective(edge), self.rules, slot.is_nitro_on)
            remaining = advance_on_edge(racer, edge, speed, remaining)

            if racer.edge_progress >= 1.0:
                self.arrive(slot, edge.id)

            if remaining <= 0:
                return

    def try_depart(self, slot: RacerSlot) -> None:
        racer = slot.racer
        edge_id = slot.driver.choose_next_edge(self, racer)

        if edge_id is None:
            self.wait(slot, "no open route")
            return

        edge = self.graph.edges[edge_id]
        if self.graph.is_blocked(edge) or not leaves_from(edge, racer.current_vertex):
            self.wait(slot, "route blocked")
            return

        wants_nitro = self.pit.wants_new_nitro(slot, self)
        cost = self.entry_cost(slot, edge, wants_nitro)

        # Nitro is optional, so a tank short only for the nitro rate drives on without it.
        if wants_nitro and racer.fuel < cost:
            wants_nitro = False
            cost = self.entry_cost(slot, edge, wants_nitro)

        if racer.fuel < cost:
            self.handle_no_fuel(slot)
            return

        if wants_nitro:
            self.pit.start_nitro(slot, self.time)

        slot.entry_fuel = cost
        racer.edge_id = edge_id
        racer.edge_progress = 0.0
        self.resume(slot)

    def entry_cost(self, slot: RacerSlot, edge: Edge, wants_nitro: bool) -> int:
        is_nitro = slot.is_nitro_on or wants_nitro
        return resources.edge_fuel(edge, self.graph.effective(edge), self.rules, is_nitro)

    def slot_of(self, racer_id: int) -> RacerSlot:
        for slot in self.slots:
            if slot.racer.racer_id == racer_id:
                return slot

        raise KeyError(f"no racer {racer_id}")

    def request_nitro(self, racer_id: int) -> bool:
        """Nitro now, for a player; False with no charge, nitro already on, or too little fuel."""
        return self.pit.request_nitro(self.slot_of(racer_id), self.time)

    def wait(self, slot: RacerSlot, reason: str) -> None:
        racer = slot.racer
        if racer.status == RacerStatus.WAITING:
            return

        racer.status = RacerStatus.WAITING
        racer.wait_started_at = self.time
        slot.wait_reason = reason
        self.publish(GameEventType.RACER_WAITING, racer.racer_id, reason=reason)

    def give_up_waiting(self, slot: RacerSlot) -> None:
        """A car still short of fuel at the wait limit has run out; any other wait means
        there was no way on."""
        if slot.wait_reason == FUEL_WAIT_REASON:
            self.run_out_of_fuel(slot)
            return

        self.retire(slot, "no route")

    def resume(self, slot: RacerSlot) -> None:
        racer = slot.racer
        if racer.status == RacerStatus.WAITING:
            self.log.add(self.time, "RESUME", racer.racer_id)

        racer.status = RacerStatus.RACING
        racer.wait_started_at = None

    def handle_no_fuel(self, slot: RacerSlot) -> None:
        """Refuel at an open station, wait at a closed one or while an open station is in reach,
        otherwise retire."""
        racer = slot.racer
        here = racer.current_vertex

        if resources.is_open_station(self.graph, here):
            self.pit.start_refuel(slot, resources.fill_amount(racer, self.rules), self.time)
            return

        if self.graph.vertices[here].type == VertexType.FUEL_STATION:
            self.wait(slot, "station closed")
            return

        if resources.has_station_in_reach(self.graph, here, racer.fuel, self.rules):
            self.wait(slot, FUEL_WAIT_REASON)
            return

        self.run_out_of_fuel(slot)

    def run_out_of_fuel(self, slot: RacerSlot) -> None:
        racer = slot.racer
        self.publish(GameEventType.OUT_OF_FUEL, racer.racer_id, vertex_id=racer.current_vertex)
        self.retire(slot, "out of fuel")

    def retire(self, slot: RacerSlot, reason: str) -> None:
        slot.racer.status = RacerStatus.DNF
        slot.racer.total_time = self.time
        self.publish(GameEventType.DNF, slot.racer.racer_id, reason=reason)

    def arrive(self, slot: RacerSlot, edge_id: int) -> None:
        racer = slot.racer
        racer.current_vertex = self.graph.edges[edge_id].other(racer.current_vertex)
        racer.edge_id = None
        racer.edge_progress = 0.0

        racer.fuel -= slot.entry_fuel
        slot.entry_fuel = 0
        slot.driver.on_arrival(self, racer, edge_id)
        self.pit.check_fuel_low(slot)

        self.record_progress(slot)
        if racer.status == RacerStatus.FINISHED:
            return

        self.pit.collect_nitro(slot)
        self.pit.offer_refuel(slot, self)

    def record_progress(self, slot: RacerSlot) -> None:
        racer = slot.racer
        arrival = record_arrival(racer, racer.current_vertex, self.track)
        count = len(self.track.checkpoint_sequence)

        if arrival.passed_checkpoint is not None:
            index = arrival.passed_checkpoint
            self.publish(GameEventType.CHECKPOINT_PASSED, racer.racer_id, index=index, count=count)

        if arrival.missed_checkpoint is not None:
            index = arrival.missed_checkpoint
            self.publish(GameEventType.CHECKPOINT_MISSED, racer.racer_id, index=index)

        if arrival.completed_lap:
            self.complete_lap(slot)

    def complete_lap(self, slot: RacerSlot) -> None:
        racer = slot.racer
        lap_time = self.time - racer.lap_start_time
        racer.lap_start_time = self.time

        if racer.fastest_lap is None or lap_time < racer.fastest_lap:
            racer.fastest_lap = lap_time

        laps = self.track.laps
        self.publish(GameEventType.LAP_COMPLETE, racer.racer_id, lap=racer.laps_done, laps=laps)

        if racer.laps_done == laps - 1:
            self.publish(GameEventType.FINAL_LAP, racer.racer_id)

        if racer.laps_done >= laps:
            self.finish(slot)

    def finish(self, slot: RacerSlot) -> None:
        racer = slot.racer
        racer.status = RacerStatus.FINISHED
        racer.total_time = self.time
        self.finish_order.append(racer.racer_id)

        if self.leader_finish_time is None:
            self.leader_finish_time = self.time

        position = len(self.finish_order)
        self.publish(GameEventType.RACER_FINISHED, racer.racer_id, position=position)

    def time_limit(self) -> float:
        """2x the leader's finish time plus 30 s; the hard cap until anyone finishes."""
        if self.leader_finish_time is None:
            return self.rules.race.hard_time_cap

        race = self.rules.race
        return race.time_limit_factor * self.leader_finish_time + race.time_limit_extra

    def check_race_end(self) -> None:
        is_everyone_done = True
        for slot in self.slots:
            if slot.racer.status not in DONE:
                is_everyone_done = False

        if is_everyone_done or self.time >= self.time_limit():
            self.end_race()

    def end_race(self) -> None:
        self.is_finished = True
        self.results = build_results(self.slots, self.track)

        order = [result.racer_id for result in self.results]
        self.publish(GameEventType.RACE_FINISH, order=order)

    def snapshot(self) -> RaceSnapshot:
        return make_snapshot(self.time, self.tick, self.is_finished, self.slots, self.track)
