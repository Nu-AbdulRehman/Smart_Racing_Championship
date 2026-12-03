"""Player settings saved to settings.json: volumes, theme, effects quality, motion, speed, seed.
Unknown or broken files fall back to the defaults in config/ui.json."""

import json
from pathlib import Path
from typing import Any

from srace.ui.theme import PROJECT_ROOT


def settings_path(ui_config: dict[str, Any]) -> Path:
    return PROJECT_ROOT / ui_config["settings_file"]


def load_settings(ui_config: dict[str, Any], path: Path) -> dict[str, Any]:
    settings = dict(ui_config["settings_defaults"])
    if not path.exists():
        return settings

    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return settings

    # Only known keys of the right type are kept, so an old file cannot break the game.
    for key, default in ui_config["settings_defaults"].items():
        if key in saved and type(saved[key]) is type(default):
            settings[key] = saved[key]

    return settings


def save_settings(settings: dict[str, Any], path: Path) -> None:
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
