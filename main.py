"""Entry point: python main.py opens the menu; --track <name|path> previews one circuit."""

import argparse
from pathlib import Path

from srace.core.track_io import load_track
from srace.ui.app import App
from srace.ui.scenes.algorithm_lab import AlgorithmLabScene
from srace.ui.scenes.main_menu import MainMenuScene
from srace.ui.scenes.track_preview import TrackPreviewScene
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

    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    ui_config = load_ui_config()

    settings = load_settings(ui_config, settings_path(ui_config))
    if arguments.theme is not None:
        settings["theme"] = arguments.theme

    app = App(ui_config, settings)
    app.register("algorithm_lab", AlgorithmLabScene)
    app.push(MainMenuScene(app))

    if arguments.track is not None:
        app.push(TrackPreviewScene(app, load_track(track_path(arguments.track))))

    app.run()


if __name__ == "__main__":
    main()
