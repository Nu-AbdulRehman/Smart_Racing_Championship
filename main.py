"""Entry point: python main.py opens the menu; --track <name|path> previews one circuit.
--vfx-debug with --track opens the effects debug screen; --headless runs a race with no window."""

import argparse
from pathlib import Path

from srace.core.models import RaceResult
from srace.core.rules import load_rules
from srace.core.track_io import load_track
from srace.engine.headless import run_race
from srace.ui.app import App
from srace.ui.scenes.algorithm_lab import AlgorithmLabScene
from srace.ui.scenes.dashboard import DashboardScene
from srace.ui.scenes.main_menu import MainMenuScene
from srace.ui.scenes.racing import RacingScene
from srace.ui.scenes.track_explorer import TrackExplorerScene
from srace.ui.scenes.track_preview import TrackPreviewScene
from srace.ui.scenes.vfx_debug import VFXDebugScene
from srace.ui.settings import load_settings, settings_path
from srace.ui.theme import PROJECT_ROOT, THEME_NAMES, load_ui_config


def track_path(name_or_path: str) -> Path:
    named = PROJECT_ROOT / "data" / "tracks" / f"circuit_{name_or_path}.json"
    if named.exists():
        return named

    return Path(name_or_path)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Smart Racing Championship")
    parser.add_argument("--track", help="preview a circuit name or track JSON path")
    parser.add_argument("--theme", choices=THEME_NAMES, default=None)
    parser.add_argument(
        "--vfx-debug", action="store_true", help="effects debug screen (needs --track)"
    )
    parser.add_argument("--headless", action="store_true", help="run a race with no window")
    parser.add_argument("--seed", type=int, default=None, help="seed shown with the results")

    arguments = parser.parse_args()
    if (arguments.vfx_debug or arguments.headless) and arguments.track is None:
        parser.error("--vfx-debug and --headless need --track")

    return arguments


def finish_label(result: RaceResult) -> str:
    """A car still racing when the time limit ends the race has no finish time."""
    if result.is_dnf:
        return "DNF"

    if result.finish_time is None:
        return "time limit"

    return f"{result.finish_time:.2f} s"


def run_headless(arguments: argparse.Namespace) -> None:
    """Prints the result table and the race log hash, which is the same on every run."""
    track = load_track(track_path(arguments.track))
    engine = run_race(track, load_rules())

    print(f"{track.name}  seed {arguments.seed}  race time {engine.time:.2f} s")
    for result in engine.results:
        finish = finish_label(result)
        print(f"P{result.position}  racer {result.racer_id}  laps {result.laps_done}  {finish}")

    print(f"log {len(engine.log)} lines  sha256 {engine.log.digest()}")


def main() -> None:
    arguments = parse_arguments()
    if arguments.headless:
        run_headless(arguments)
        return

    ui_config = load_ui_config()

    settings = load_settings(ui_config, settings_path(ui_config))
    if arguments.theme is not None:
        settings["theme"] = arguments.theme

    app = App(ui_config, settings)
    app.register("algorithm_lab", AlgorithmLabScene)
    app.register("championship", DashboardScene)
    app.register("racing", RacingScene)
    app.register("track_explorer", TrackExplorerScene)
    app.push(MainMenuScene(app))

    if arguments.track is not None:
        track = load_track(track_path(arguments.track))
        scene_type = VFXDebugScene if arguments.vfx_debug else TrackPreviewScene
        app.push(scene_type(app, track))

    app.run()


if __name__ == "__main__":
    main()
