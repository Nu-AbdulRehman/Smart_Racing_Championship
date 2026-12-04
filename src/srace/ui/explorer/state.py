"""Everything the Track Explorer shows for one circuit, recomputed only when something changes.
The scene changes the selection, preset, weights and closed roads; drawing only reads."""

from dataclasses import asdict
from pathlib import Path
from typing import Any

from srace.algorithms.routing import RouteOption, RouteRequest, compare_routes, plan_route
from srace.algorithms.track_validator import ValidatorLimits, load_limits, validate_track
from srace.algorithms.traversal import bounded_simple_paths
from srace.core.cost import (
    CUSTOM_PRESET,
    CostModel,
    CostWeights,
    PresetBook,
    Reference,
    load_presets,
    reference_from_dict,
    reference_values,
)
from srace.core.graph import EdgeStatus
from srace.core.rules import Rules, load_rules
from srace.core.track_io import Track, load_track
from srace.ui.explorer.advice import advise
from srace.ui.explorer.analysis import (
    cycle_edges,
    most_contested_target,
    option_with_label,
    reachable_from,
    search_counts,
    track_dead_ends,
)
from srace.ui.menu_data import TRACKS_DIR

WEIGHT_NAMES = ("distance", "time", "fuel", "risk", "obstacle")
CUSTOM = CUSTOM_PRESET


def circuit_path(name: str, tracks_dir: Path = TRACKS_DIR) -> Path:
    """A circuit name like "city", or the stem of any other track file such as a rejected one."""
    named = tracks_dir / f"circuit_{name}.json"
    if named.exists():
        return named

    return tracks_dir / f"{name}.json"


def track_reference(track: Track, book: PresetBook) -> Reference:
    if track.reference:
        return reference_from_dict(track.reference)

    return reference_values(track.graph, book.terms)


def load_explorer_state(
    name: str, config: dict[str, Any], preset: str = "balanced", laps: int | None = None
) -> "ExplorerState":
    track = load_track(circuit_path(name))
    setup = (load_rules(), load_presets(), load_limits())

    return ExplorerState(track, config, setup, preset, laps)


class ExplorerState:
    def __init__(
        self,
        track: Track,
        config: dict[str, Any],
        setup: tuple[Rules, PresetBook, ValidatorLimits],
        preset: str,
        laps: int | None = None,
    ) -> None:
        self.track = track
        self.graph = track.graph
        self.config = config
        self.rules, self.book, limits = setup

        self.reference = track_reference(track, self.book)
        self.laps = laps or track.laps
        self.preset_names = list(self.book.presets) + [CUSTOM]
        self.preset = preset if preset in self.preset_names else self.preset_names[0]

        # Custom starts from the first preset, so the sliders open at sensible values.
        self.custom_weights = self.book.presets[self.preset_names[0]]
        self.report = validate_track(track, limits, self.rules.fuel)

        self.source = track.start_vertex
        budget = config["alternative_step_budget"]
        self.target = most_contested_target(track, self.models(), budget)
        self.refresh_all()

    def models(self) -> dict[str, CostModel]:
        factor = self.rules.fuel.difficulty_factor
        models = {}

        for name in self.book.presets:
            models[name] = self.book.model(name, self.reference, factor)

        models[CUSTOM] = self.book.custom(self.custom_weights, self.reference, factor)
        return models

    def model(self) -> CostModel:
        return self.models()[self.preset]

    def refresh_all(self) -> None:
        self.dead_ends = track_dead_ends(self.track)
        self.cycle_edges = cycle_edges(self.graph)

        self.refresh_pair()
        self.refresh_race()

    def refresh_pair(self) -> None:
        """Reachability and the DFS alternatives for the pair, then the weighted comparison.
        The DFS searches stop at the step budget, so a pick never freezes the screen."""
        self.reachable = reachable_from(self.graph, self.source)
        self.alternatives: list[list[int]] = []

        if self.is_target_reachable():
            config = self.config
            most, longest = config["max_alternatives"], config["alternative_max_len"]
            self.alternatives = bounded_simple_paths(
                self.graph,
                self.source,
                self.target,
                most,
                longest,
                max_steps=config["alternative_step_budget"],
            )

        self.refresh_options()

    def refresh_options(self) -> None:
        """The parts that depend on the weights: the preset comparison and search effort."""
        self.options: list[RouteOption] = []
        self.search_counts = None
        if not self.is_target_reachable():
            return

        graph, source, target = self.graph, self.source, self.target
        budget = self.config["alternative_step_budget"]
        self.options = compare_routes(graph, source, target, self.models(), max_steps=budget)
        self.search_counts = search_counts(graph, source, target, self.model())

    def refresh_race(self) -> None:
        """The full-race plan for the active preset and the resource advice along it."""
        track = self.track
        request = RouteRequest(
            track.start_vertex,
            list(track.checkpoint_sequence),
            track.lap_boundary_vertex,
            laps_remaining=self.laps,
        )
        self.race_plan = plan_route(self.graph, request, self.model())
        self.advice = None

        if not self.race_plan.is_feasible:
            return

        budget = self.config["pickup_budget_tenths"]
        fuel_seconds = self.config["fuel_seconds_per_unit"]

        route = self.race_plan.route_edges()
        self.advice = advise(track, route, self.rules, budget, fuel_seconds)

    def select_source(self, vertex_id: int) -> None:
        self.source = vertex_id
        self.refresh_pair()

    def select_target(self, vertex_id: int) -> None:
        self.target = vertex_id
        self.refresh_pair()

    def set_weight(self, name: str, value: float) -> None:
        values = asdict(self.custom_weights)
        values[name] = value
        self.custom_weights = CostWeights(**values)

        self.refresh_options()
        if self.preset == CUSTOM:
            self.refresh_race()

    def cycle_preset(self) -> None:
        index = self.preset_names.index(self.preset)
        self.preset = self.preset_names[(index + 1) % len(self.preset_names)]

        self.refresh_options()
        self.refresh_race()

    def toggle_road(self, edge_id: int) -> None:
        """A what-if closure on this explorer's own copy of the track."""
        edge = self.graph.edges[edge_id]
        if edge.status == EdgeStatus.BLOCKED:
            edge.status = EdgeStatus.OPEN
        else:
            edge.status = EdgeStatus.BLOCKED

        self.refresh_all()

    def is_target_reachable(self) -> bool:
        return self.target in self.reachable

    def option_for(self, label: str) -> RouteOption | None:
        return option_with_label(self.options, label)

    def selected_option(self) -> RouteOption | None:
        return self.option_for(self.preset)

    def selected_path(self) -> list[int]:
        option = self.selected_option()
        if option is None:
            return []

        return option.path_edges

    def table_rows(self) -> tuple[list[list[str]], int | None]:
        """One row per distinct route, its cost split under the active preset."""
        rows = []
        highlight = None

        for index, option in enumerate(self.options):
            rows.append(option_row(option, self.preset, self.config["short_names"]))
            if self.preset in option.labels:
                highlight = index

        return rows, highlight


def option_row(option: RouteOption, preset: str, short_names: dict[str, str]) -> list[str]:
    names = []
    for label in option.labels:
        names.append(short_names.get(label, label.upper()))

    split = option.breakdowns[preset]
    totals = [f"{option.distance:.0f}", f"{option.time:.1f}", f"{option.fuel:.1f}"]
    terms = [split.distance, split.time, split.fuel, split.risk, split.obstacle, split.total]

    cells = [" ".join(names)] + totals + [f"{option.max_difficulty:.0f}"]
    for term in terms:
        cells.append(f"{term:.2f}")

    return cells
