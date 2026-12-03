"""Counters and trace steps shared by every algorithm, the Algorithm Lab and the experiments.
With counters=None and tracer=None an algorithm pays one boolean check per step."""

from dataclasses import dataclass, field
from typing import Any

STEP_KINDS = (
    "visit",
    "enqueue",
    "relax",
    "heap_push",
    "heap_pop",
    "dp_cell",
    "compare",
    "swap",
)


@dataclass(slots=True)
class Counters:
    counts: dict[str, int] = field(default_factory=dict)

    def add(self, name: str, amount: int = 1) -> None:
        self.counts[name] = self.counts.get(name, 0) + amount

    def get(self, name: str) -> int:
        return self.counts.get(name, 0)

    def snapshot(self) -> dict[str, int]:
        return dict(self.counts)

    def reset(self) -> None:
        self.counts.clear()


@dataclass(slots=True, frozen=True)
class TraceStep:
    kind: str
    payload: Any
    counters: dict[str, int]


@dataclass(slots=True)
class Tracer:
    steps: list[TraceStep] = field(default_factory=list)

    def emit(self, kind: str, payload: Any = None, counters: Counters | None = None) -> None:
        snapshot = counters.snapshot() if counters is not None else {}
        self.steps.append(TraceStep(kind, payload, snapshot))

    def __len__(self) -> int:
        return len(self.steps)


def record(kind: str, payload: Any, counters: Counters | None, tracer: Tracer | None) -> None:
    """Count one step under its kind, then trace it with the counts so far.
    Callers guard with one hoisted `is_instrumented` flag to keep the no-op path cheap."""
    if counters is not None:
        counters.add(kind)

    if tracer is not None:
        tracer.emit(kind, payload, counters)
