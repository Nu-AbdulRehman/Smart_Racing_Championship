"""Choices for the Quick Race screen, read from the circuit files and the config files.
Each returns an empty list when its file is missing, so the screen can say so."""

import json
from pathlib import Path

from srace.ui.theme import CONFIG_DIR, PROJECT_ROOT

TRACKS_DIR = PROJECT_ROOT / "data" / "tracks"


def available_circuits(tracks_dir: Path = TRACKS_DIR) -> list[str]:
    """Circuit names from data/tracks/circuit_<name>.json, in file-name order."""
    names = []

    for path in sorted(tracks_dir.glob("circuit_*.json")):
        names.append(path.stem.removeprefix("circuit_"))

    return names


def preset_names(config_dir: Path = CONFIG_DIR) -> list[str]:
    path = config_dir / "cost_presets.json"
    if not path.exists():
        return []

    presets = json.loads(path.read_text(encoding="utf-8"))["presets"]
    return list(presets)


def lap_choices(config_dir: Path = CONFIG_DIR) -> list[str]:
    path = config_dir / "rules.json"
    if not path.exists():
        return []

    race = json.loads(path.read_text(encoding="utf-8"))["race"]

    choices = []
    for laps in range(race["min_laps"], race["max_laps"] + 1):
        choices.append(str(laps))

    return choices
