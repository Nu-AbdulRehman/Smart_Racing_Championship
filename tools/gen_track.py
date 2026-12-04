"""Generates a circuit from a seed and saves it, plus the first rejected candidate and why.
Usage: python tools/gen_track.py --seed 7 [--out data/tracks/circuit_generated.json]"""

import argparse
import json
from pathlib import Path

from srace.algorithms.track_generator import (
    GenerationResult,
    GeneratorInputs,
    generate_track,
    load_generator_settings,
)
from srace.algorithms.track_validator import load_limits
from srace.core.cost import load_presets
from srace.core.rules import load_rules
from srace.core.track_io import save_track, track_to_dict

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "data" / "tracks" / "circuit_generated.json"
DEFAULT_REJECTED = ROOT / "data" / "tracks" / "rejected_candidate.json"


def build_inputs() -> GeneratorInputs:
    rules = load_rules()
    settings = load_generator_settings()
    presets = load_presets()

    return GeneratorInputs(
        settings, load_limits(), rules.fuel, presets.terms, rules.race.laps, presets=presets
    )


def save_first_rejection(result: GenerationResult, path: Path) -> bool:
    """Saves the first rejected candidate that got far enough to have a layout."""
    for attempt in result.rejected():
        if attempt.track is None:
            continue

        raw = track_to_dict(attempt.track)
        raw["rejection_reasons"] = list(attempt.report.reasons)
        path.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
        return True

    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a circuit from a seed.")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--rejected-out", type=Path, default=DEFAULT_REJECTED)
    args = parser.parse_args()

    result = generate_track(args.seed, build_inputs())
    for attempt in result.rejected():
        print(f"attempt {attempt.number} rejected: {'; '.join(attempt.report.reasons)}")

    if save_first_rejection(result, args.rejected_out):
        print(f"rejected candidate saved to {args.rejected_out}")

    if result.track is None:
        print(f"no valid circuit for seed {args.seed}")
        return

    save_track(result.track, args.out)
    print(f"valid circuit after {len(result.attempts)} attempts saved to {args.out}")


if __name__ == "__main__":
    main()
