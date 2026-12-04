"""Shared generator inputs built from the real config files."""

from srace.algorithms.track_generator import GeneratorInputs, load_generator_settings
from srace.algorithms.track_validator import load_limits
from srace.core.cost import load_presets
from srace.core.rules import load_rules

RULES = load_rules()
LIMITS = load_limits()


def generator_inputs() -> GeneratorInputs:
    return GeneratorInputs(
        load_generator_settings(), LIMITS, RULES.fuel, load_presets().terms, RULES.race.laps
    )
