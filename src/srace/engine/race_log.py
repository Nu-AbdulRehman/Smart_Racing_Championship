"""Deterministic race log: one text line per notable event, and a hash for replay tests.
Floats are written with fixed precision and details in key order, so equal races hash equal."""

import hashlib
from typing import Any


def format_value(value: Any) -> str:
    if isinstance(value, float):
        return f"{value:.4f}"

    return str(value)


class RaceLog:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def add(self, time: float, label: str, racer_id: int | None = None, **details: Any) -> None:
        racer = "-" if racer_id is None else str(racer_id)
        parts = [f"{time:.4f}", label, racer]

        for key in sorted(details):
            parts.append(f"{key}={format_value(details[key])}")

        self.lines.append("|".join(parts))

    def digest(self) -> str:
        text = "\n".join(self.lines)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def __len__(self) -> int:
        return len(self.lines)
