from srace.core.effects import (
    ActiveEffect,
    EffectKind,
    EffectResolver,
    EffectStore,
    resolve_edge,
    resolve_vertex,
    status_of,
)
from srace.core.graph import RESTRICTED_SPEED_CAP, EdgeStatus
from tests.engine.scheduler_helpers import small_graph

EDGE = ("edge", 2)
VERTEX = ("vertex", 10)


def oil(effect_id: int, penalty: float) -> ActiveEffect:
    return ActiveEffect(effect_id, EffectKind.OIL, penalty, None, "oil_spill")


def cap(effect_id: int, limit: float) -> ActiveEffect:
    return ActiveEffect(effect_id, EffectKind.SPEED_CAP, limit, None, "speed_restriction")


def block(effect_id: int, source: str = "road_blockage") -> ActiveEffect:
    return ActiveEffect(effect_id, EffectKind.BLOCK, 1.0, None, source)


def test_no_effects_leaves_edge_open():
    edge = small_graph().edges[2]

    state = resolve_edge(edge, False, [])

    assert status_of(state) == EdgeStatus.OPEN
    assert state.difficulty == 2.0
    assert state.speed_cap is None
    assert state.has_oil is False


def test_any_block_makes_edge_blocked():
    edge = small_graph().edges[1]

    assert resolve_edge(edge, False, [cap(1, 30.0), block(2)]).is_blocked
    assert resolve_edge(edge, True, []).is_blocked


def test_largest_oil_penalty_is_added_to_difficulty():
    edge = small_graph().edges[2]

    state = resolve_edge(edge, False, [oil(1, 1.0), oil(2, 2.5), oil(3, 0.5)])

    assert state.difficulty == 4.5
    assert state.has_oil is True
    assert status_of(state) == EdgeStatus.RESTRICTED


def test_smallest_speed_cap_wins():
    edge = small_graph().edges[1]

    state = resolve_edge(edge, False, [cap(1, 40.0), cap(2, 25.0)])

    assert state.speed_cap == 25.0
    assert status_of(state) == EdgeStatus.RESTRICTED


def test_resolver_feeds_graph_effective_and_status():
    graph = small_graph()
    resolver = EffectResolver(graph)

    resolver.add(EDGE, oil(1, 2.0))
    resolver.add(EDGE, cap(2, 20.0))

    state = graph.effective(graph.edges[2])
    assert (state.difficulty, state.speed_cap) == (4.0, 20.0)
    assert graph.edges[2].status == EdgeStatus.RESTRICTED


def test_overlapping_oil_and_restriction_end_separately():
    graph = small_graph()
    resolver = EffectResolver(graph)
    resolver.add(EDGE, oil(1, 2.0))
    resolver.add(EDGE, cap(2, 20.0))

    resolver.remove(EDGE, 1)
    state = graph.effective(graph.edges[2])
    assert (state.difficulty, state.speed_cap) == (2.0, 20.0)

    resolver.remove(EDGE, 2)
    assert graph.edges[2].status == EdgeStatus.OPEN


def test_blocked_edge_is_skipped_by_neighbors():
    graph = small_graph()
    resolver = EffectResolver(graph)

    resolver.add(("edge", 1), block(1))

    edge_ids = [edge.id for edge, _ in graph.neighbors(0)]
    assert edge_ids == [3]


def test_road_block_survives_shortcut_reopening():
    graph = small_graph()
    resolver = EffectResolver(graph)
    resolver.add(("edge", 3), block(1))

    resolver.set_base_open(3, False)
    resolver.set_base_open(3, True)

    assert graph.edges[3].status == EdgeStatus.BLOCKED


def test_remove_by_source_only_touches_that_source():
    store = EffectStore()
    store.add(EDGE, block(1, "road_blockage"))
    store.add(EDGE, block(2, "other"))
    store.add(EDGE, block(3, "road_blockage"))

    removed = store.remove_by_source(EDGE, EffectKind.BLOCK, "road_blockage")

    assert [effect.effect_id for effect in removed] == [1, 3]
    assert len(store.active(EDGE)) == 1


def test_road_loaded_as_restricted_keeps_its_cap_after_effects_end():
    graph = small_graph()
    graph.edges[2].status = EdgeStatus.RESTRICTED
    resolver = EffectResolver(graph)

    resolver.add(EDGE, oil(1, 1.0))
    resolver.remove(EDGE, 1)

    assert resolver.effective(graph.edges[2]).speed_cap == RESTRICTED_SPEED_CAP
    assert graph.edges[2].status == EdgeStatus.RESTRICTED


def test_remove_missing_effect_returns_false():
    store = EffectStore()

    assert store.remove(EDGE, 99) is False
    assert store.targets() == []


def test_vertex_uses_newest_station_effect():
    station_off = ActiveEffect(1, EffectKind.STATION, 0.0, None, "station_availability")
    station_on = ActiveEffect(2, EffectKind.STATION, 1.0, None, "station_availability")

    assert resolve_vertex(True, []) is True
    assert resolve_vertex(True, [station_off]) is False
    assert resolve_vertex(True, [station_off, station_on]) is True


def test_resolver_switches_vertex_and_back():
    graph = small_graph()
    resolver = EffectResolver(graph)
    nitro = ActiveEffect(5, EffectKind.NITRO, 1.0, 25.0, "nitro_booster")

    resolver.add(("vertex", 11), nitro)
    assert graph.vertices[11].active is True

    resolver.remove(("vertex", 11), 5)
    assert graph.vertices[11].active is False
