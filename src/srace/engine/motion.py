"""Car speed on an edge and progress along it.
A car drives from its current vertex to the edge's other end; progress runs from 0 to 1."""

from srace.core.graph import Edge, EffectiveEdge
from srace.core.models import Racer
from srace.core.rules import Rules


def racer_speed(edge: Edge, state: EffectiveEdge, rules: Rules, is_nitro: bool) -> float:
    """Normal speed, held under any speed cap, slowed by oil, then boosted by nitro."""
    speed = edge.normal_speed

    if state.speed_cap is not None and state.speed_cap < speed:
        speed = state.speed_cap

    if state.has_oil:
        speed *= rules.race.oil_speed_factor

    if is_nitro:
        speed *= rules.nitro.speed_multiplier

    return speed


def advance_on_edge(racer: Racer, edge: Edge, speed: float, dt: float) -> float:
    """Move the car for dt seconds. Returns the seconds left over after reaching the end,
    or 0.0 while it is still on the edge."""
    if edge.distance <= 0:
        racer.edge_progress = 1.0
        return dt

    if speed <= 0:
        return 0.0

    distance_left = (1.0 - racer.edge_progress) * edge.distance
    travel = speed * dt

    if travel < distance_left:
        racer.edge_progress += travel / edge.distance
        return 0.0

    racer.edge_progress = 1.0

    return dt - distance_left / speed


def leaves_from(edge: Edge, vertex_id: int) -> bool:
    """True when a car standing at vertex_id may drive onto this edge."""
    if edge.u == vertex_id:
        return True

    return not edge.directed and edge.v == vertex_id
