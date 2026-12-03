"""Entry point: python main.py --track city (a circuit name or a track JSON path)."""

import argparse
from pathlib import Path

from srace.core.track_io import load_track
from srace.ui.app import App
from srace.ui.scenes.track_preview import TrackPreviewScene
from srace.ui.theme import PROJECT_ROOT, THEME_NAMES, load_ui_config


def track_path(name_or_path: str) -> Path:
    named = PROJECT_ROOT / "data" / "tracks" / f"circuit_{name_or_path}.json"
    if named.exists():
        return named

    return Path(name_or_path)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Smart Racing Championship")
    parser.add_argument("--track", required=True, help="circuit name or track JSON path")
    parser.add_argument("--theme", choices=THEME_NAMES, default=None)

    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    track = load_track(track_path(arguments.track))

    app = App(load_ui_config(), arguments.theme)
    app.push(TrackPreviewScene(app, track))
    app.run()


if __name__ == "__main__":
    main()
