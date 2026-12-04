"""Road tables for the three hand-made circuits, read by tools/author_tracks.py.
A road is (u, v, difficulty, options); events name their target road by its two ends."""

import math

PLAIN: dict = {}


def road_id(roads: list[tuple], u: int, v: int) -> int:
    for index, road in enumerate(roads):
        if (road[0], road[1]) in ((u, v), (v, u)):
            return index

    raise KeyError(f"no road between {u} and {v}")


def event(time: float, kind: str, target: int, action: str, value: float | None = None) -> dict:
    raw = {"time": time, "kind": kind, "target": target, "action": action}
    if value is not None:
        raw["value"] = value

    return raw


def harbor_vertices() -> list[tuple]:
    """A 20-vertex oval round the harbour; vertices 4 and 13 bulge out round the docks."""
    types = {0: "start", 7: "fuel_station", 10: "nitro_pickup", 17: "fuel_station"}
    for checkpoint in (1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 16, 18):
        types[checkpoint] = "checkpoint"

    vertices = []
    for index in range(20):
        angle = math.radians(90 + 18 * index)
        bulge = 1.22 if index in (4, 13) else 1.0
        x = round(800 + 620 * bulge * math.cos(angle), 1)
        y = round(500 + 340 * bulge * math.sin(angle), 1)
        vertices.append((x, y, types.get(index, "intersection")))

    vertices.append((1180.0, 500.0, "dead_end"))

    return vertices


def harbor() -> dict:
    roads = []
    rough = {(5, 6): 2, (9, 10): 2, (16, 17): 2, (19, 0): 2}
    for index in range(20):
        pair = (index, (index + 1) % 20)
        roads.append((pair[0], pair[1], rough.get(pair, 1), PLAIN))

    roads[road_id(roads, 8, 9)] = (8, 9, 1, {"obstacle": 0.3})
    roads.append((3, 5, 4, {"shortcut": True, "curve": 1.0}))
    roads.append((12, 14, 4, {"shortcut": True, "curve": 1.0}))
    roads.append((7, 17, 3, {"curve": 1.15}))
    roads.append((15, 20, 2, PLAIN))

    events = [
        event(25.0, "nitro_booster", 10, "spawn"),
        event(35.0, "road_blockage", road_id(roads, 6, 7), "start"),
        event(80.0, "road_blockage", road_id(roads, 6, 7), "end"),
        event(50.0, "shortcut_toggle", road_id(roads, 12, 14), "close"),
        event(110.0, "shortcut_toggle", road_id(roads, 12, 14), "open"),
        event(60.0, "oil_spill", road_id(roads, 9, 10), "start"),
        event(70.0, "speed_restriction", road_id(roads, 16, 17), "start", 12.0),
        event(90.0, "station_availability", 7, "off"),
    ]

    checkpoints = [1, 2, 3, 5, 6, 8, 9, 11, 12, 14, 16, 18]
    return {
        "name": "Harbor Loop",
        "vertices": harbor_vertices(),
        "roads": roads,
        "start": 0,
        "checkpoints": checkpoints,
        "events": events,
        "fuel_factor": 0.6,
    }


MOUNTAIN_VERTICES = [
    (800, 920, "start"),
    (1050, 920, "checkpoint"),
    (1300, 890, "fuel_station"),
    (1460, 780, "checkpoint"),
    (1200, 690, "checkpoint"),
    (1470, 600, "intersection"),
    (1200, 500, "checkpoint"),
    (1460, 400, "checkpoint"),
    (1250, 260, "fuel_station"),
    (1000, 180, "checkpoint"),
    (750, 200, "nitro_pickup"),
    (500, 260, "checkpoint"),
    (300, 380, "intersection"),
    (560, 480, "checkpoint"),
    (250, 580, "checkpoint"),
    (560, 690, "checkpoint"),
    (300, 800, "checkpoint"),
    (530, 920, "checkpoint"),
    (1680, 600, "dead_end"),
    (90, 450, "dead_end"),
]


def mountain() -> dict:
    """Two-way switchbacks up the east face, a ridge, one-way hairpins down the west face."""
    downhill = {"one_way": True, "curve": 1.25}
    roads = [
        (0, 1, 1, PLAIN),
        (1, 2, 1, PLAIN),
        (2, 3, 2, {"curve": 1.15}),
        (3, 4, 3, {"curve": 1.2}),
        (4, 5, 3, {"curve": 1.2}),
        (5, 6, 3, {"curve": 1.2}),
        (6, 7, 3, {"curve": 1.2, "obstacle": 0.4}),
        (7, 8, 2, {"curve": 1.15}),
        (8, 9, 2, PLAIN),
        (9, 10, 2, PLAIN),
        (10, 11, 2, PLAIN),
        (11, 12, 2, {"one_way": True}),
        (12, 13, 4, downhill),
        (13, 14, 4, downhill),
        (14, 15, 4, downhill),
        (15, 16, 3, downhill),
        (16, 17, 2, {"one_way": True}),
        (17, 0, 1, PLAIN),
        (4, 6, 3, {"shortcut": True, "curve": 1.0}),
        (9, 11, 5, {"shortcut": True, "curve": 1.0}),
        (5, 18, 2, PLAIN),
        (12, 19, 2, PLAIN),
    ]

    events = [
        event(20.0, "nitro_booster", 10, "spawn"),
        event(40.0, "oil_spill", road_id(roads, 13, 14), "start"),
        event(55.0, "road_blockage", road_id(roads, 4, 5), "start"),
        event(95.0, "road_blockage", road_id(roads, 4, 5), "end"),
        event(65.0, "shortcut_toggle", road_id(roads, 9, 11), "close"),
        event(120.0, "shortcut_toggle", road_id(roads, 9, 11), "open"),
        event(80.0, "speed_restriction", road_id(roads, 2, 3), "start", 14.0),
        event(100.0, "station_availability", 8, "off"),
        event(130.0, "oil_spill", road_id(roads, 14, 15), "start"),
    ]

    checkpoints = [1, 3, 4, 6, 7, 9, 11, 13, 14, 15, 16, 17]
    return {
        "name": "Mountain Pass",
        "vertices": MOUNTAIN_VERTICES,
        "roads": roads,
        "start": 0,
        "checkpoints": checkpoints,
        "events": events,
        "fuel_factor": 0.55,
        # At plain speeds a 3-lap race needs about 610 s, over the 600 s cap for a race
        # nobody has finished yet; 1.2 leaves the leader about 80 s to spare.
        "speed_factor": 1.2,
    }


CITY_COLUMNS = 6
CITY_ROWS = 5


def city_vertices() -> list[tuple]:
    types = {12: "start", 15: "fuel_station", 27: "fuel_station", 9: "nitro_pickup"}
    for checkpoint in CITY_CHECKPOINTS:
        types[checkpoint] = "checkpoint"

    vertices = []
    for row in range(CITY_ROWS):
        for column in range(CITY_COLUMNS):
            vertex_id = row * CITY_COLUMNS + column
            vertices.append(
                (250 + 220 * column, 150 + 175 * row, types.get(vertex_id, "intersection"))
            )

    vertices.append((470 + 110, 500 + 87, "dead_end"))
    vertices.append((1130 + 110, 150 - 75, "dead_end"))

    return vertices


CITY_CHECKPOINTS = [1, 3, 10, 5, 17, 23, 28, 26, 21, 14, 8, 19, 25, 18]


def city_street(u: int, v: int) -> tuple:
    """Row 2 is a fast but risky expressway; the outer ring is calm; the rest is mixed."""
    row_u, row_v = u // CITY_COLUMNS, v // CITY_COLUMNS
    column_u, column_v = u % CITY_COLUMNS, v % CITY_COLUMNS

    if row_u == row_v == 2:
        return (u, v, 4, {"speed": 40.0, "curve": 1.0})

    if row_u == row_v and row_u in (0, CITY_ROWS - 1):
        return (u, v, 1, PLAIN)
    if column_u == column_v and column_u in (0, CITY_COLUMNS - 1):
        return (u, v, 1, PLAIN)

    return (u, v, 2 + (u + v) % 2, PLAIN)


def city() -> dict:
    roads = []
    for row in range(CITY_ROWS):
        for column in range(CITY_COLUMNS):
            here = row * CITY_COLUMNS + column
            if column + 1 < CITY_COLUMNS:
                roads.append(city_street(here, here + 1))
            if row + 1 < CITY_ROWS:
                roads.append(city_street(here, here + CITY_COLUMNS))

    roads[road_id(roads, 20, 21)] = (20, 21, 3, {"obstacle": 0.5})
    roads.append((7, 14, 2, {"curve": 1.0}))
    roads.append((22, 29, 2, {"curve": 1.0}))
    roads.append((3, 10, 5, {"shortcut": True, "curve": 1.0}))
    roads.append((19, 26, 5, {"shortcut": True, "curve": 1.0}))
    roads.append((10, 17, 4, {"shortcut": True, "curve": 1.0}))
    roads.append((20, 30, 3, PLAIN))
    roads.append((5, 31, 3, PLAIN))

    return {
        "name": "City Grid",
        "vertices": city_vertices(),
        "roads": roads,
        "start": 12,
        "checkpoints": CITY_CHECKPOINTS,
        "events": city_events(roads),
        "fuel_factor": 0.35,
    }


def city_events(roads: list[tuple]) -> list[dict]:
    return [
        event(20.0, "nitro_booster", 9, "spawn"),
        event(30.0, "road_blockage", road_id(roads, 14, 15), "start"),
        event(75.0, "road_blockage", road_id(roads, 14, 15), "end"),
        event(45.0, "shortcut_toggle", road_id(roads, 3, 10), "close"),
        event(100.0, "shortcut_toggle", road_id(roads, 3, 10), "open"),
        event(55.0, "oil_spill", road_id(roads, 15, 16), "start"),
        event(65.0, "speed_restriction", road_id(roads, 22, 23), "start", 12.0),
        event(85.0, "station_availability", 15, "off"),
        event(110.0, "road_blockage", road_id(roads, 25, 26), "start"),
        event(150.0, "road_blockage", road_id(roads, 25, 26), "end"),
    ]


CIRCUITS = {
    "circuit_harbor.json": harbor(),
    "circuit_mountain.json": mountain(),
    "circuit_city.json": city(),
}
