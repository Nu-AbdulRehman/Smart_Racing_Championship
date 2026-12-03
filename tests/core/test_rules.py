import dataclasses
import json
from pathlib import Path

import pytest

from srace.core.rules import DEFAULT_RULES_PATH, load_rules, rules_from_dict


def test_default_rules_match_the_frozen_table():
    rules = load_rules()

    assert rules.fuel.max_fuel == 100
    assert rules.fuel.max_purchase == 40
    assert rules.fuel.stop_time == 3.0

    assert rules.nitro.max_charges == 3
    assert rules.nitro.start_charges == 1
    assert rules.race.laps == 3

    assert rules.points.table == (25, 18, 15, 12, 10, 8, 6, 4, 2, 1)
    assert rules.recovery.max_wait == 60.0


def test_event_priorities_and_durations():
    rules = load_rules()

    assert rules.event("road_blockage").priority == 1
    assert rules.event("road_blockage").duration is None
    assert rules.event("oil_spill").duration == 20.0

    priorities = [rule.priority for rule in rules.events.values()]
    assert priorities == [1, 2, 3, 4, 5, 6]


def test_rules_are_read_only():
    rules = load_rules()

    with pytest.raises(dataclasses.FrozenInstanceError):
        rules.fuel.max_fuel = 999

    with pytest.raises(TypeError):
        rules.events["oil_spill"] = None


def test_load_from_another_file(tmp_path: Path):
    raw = json.loads(DEFAULT_RULES_PATH.read_text(encoding="utf-8"))
    raw["race"]["laps"] = 1

    path = tmp_path / "rules.json"
    path.write_text(json.dumps(raw), encoding="utf-8")

    assert load_rules(path).race.laps == 1


def test_unknown_key_is_rejected():
    raw = json.loads(DEFAULT_RULES_PATH.read_text(encoding="utf-8"))
    raw["fuel"]["unknown"] = 1

    with pytest.raises(TypeError):
        rules_from_dict(raw)
