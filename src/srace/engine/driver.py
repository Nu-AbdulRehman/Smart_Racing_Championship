"""The interface between the race engine and whoever steers a car: player, autopilot or opponent.
The engine asks; a driver answers and never changes race state itself."""

from typing import Protocol

from srace.algorithms.routing import RouteRequest
from srace.core.graph import Graph
from srace.core.models import Racer
from srace.core.rules import Rules
from srace.core.track_io import Track
from srace.engine.scheduler import AppliedBatch


class RaceView(Protocol):
    """The parts of the race a driver may read."""

    graph: Graph
    track: Track
    rules: Rules
    time: float

    def route_request(self, racer: Racer) -> RouteRequest: ...


class Driver:
    def prepare(self, race: RaceView, racer: Racer) -> None:
        """Called once when the race starts."""

    def choose_next_edge(self, race: RaceView, racer: Racer) -> int | None:
        """The edge to drive next from racer.current_vertex, or None to wait."""
        raise NotImplementedError

    def on_arrival(self, race: RaceView, racer: Racer, edge_id: int) -> None:
        """Called after the car reaches the end of edge_id."""

    def on_changes(self, race: RaceView, racer: Racer, batch: AppliedBatch) -> float | None:
        """Called after race events fire. Returns the route time change if it re-planned."""
        return None

    def want_refuel(self, race: RaceView, racer: Racer) -> int:
        """Fuel units to buy at the open station the car just reached; 0 to drive on."""
        return 0

    def wants_nitro(self, race: RaceView, racer: Racer) -> bool:
        return False

    def wants_retry(self) -> bool:
        """True once after a new order, so a waiting car tries again before the next event."""
        return False
