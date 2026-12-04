"""Entry point: python main.py opens the menu; --track <name|path> previews one circuit.
--vfx-debug with --track opens the effects debug screen on that circuit."""

import argparse
from pathlib import Path

from srace.core.track_io import load_track
from srace.ui.app import App
from srace.ui.scenes.algorithm_lab import AlgorithmLabScene
from srace.ui.scenes.dashboard import DashboardScene
from srace.ui.scenes.main_menu import MainMenuScene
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

    arguments = parser.parse_args()
    if arguments.vfx_debug and arguments.track is None:
        parser.error("--vfx-debug needs --track")

    return arguments


def main() -> None:
    arguments = parse_arguments()
    ui_config = load_ui_config()

    settings = load_settings(ui_config, settings_path(ui_config))
    if arguments.theme is not None:
        settings["theme"] = arguments.theme

    app = App(ui_config, settings)
    app.register("algorithm_lab", AlgorithmLabScene)
    app.register("championship", DashboardScene)
    app.register("track_explorer", TrackExplorerScene)
    app.push(MainMenuScene(app))

    if arguments.track is not None:
        track = load_track(track_path(arguments.track))
        scene_type = VFXDebugScene if arguments.vfx_debug else TrackPreviewScene
        app.push(scene_type(app, track))

    app.run()


if __name__ == "__main__":
    main()
