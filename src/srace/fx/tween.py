"""Easing functions and tweens that move one attribute of an object over time.
UI motion (rank slides, count-ups, fades) runs through TweenGroup.update once per frame."""

import math
from collections.abc import Callable
from typing import Any

Ease = Callable[[float], float]


def linear(t: float) -> float:
    return t


def out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


def out_back(t: float) -> float:
    # Standard overshoot constant: about 10% past the target before settling.
    overshoot = 1.70158
    shifted = t - 1

    return 1 + (overshoot + 1) * shifted**3 + overshoot * shifted**2


def in_out_sine(t: float) -> float:
    return -(math.cos(math.pi * t) - 1) / 2


class Tween:
    def __init__(
        self, target: Any, attribute: str, to: float, duration: float, ease: Ease = linear
    ) -> None:
        self.target = target
        self.attribute = attribute
        self.start = getattr(target, attribute)
        self.to = to

        self.duration = duration
        self.ease = ease
        self.elapsed = 0.0

    @property
    def is_done(self) -> bool:
        return self.elapsed >= self.duration

    def update(self, dt: float) -> None:
        self.elapsed = min(self.duration, self.elapsed + dt)
        progress = 1.0 if self.duration <= 0 else self.elapsed / self.duration

        value = self.start + (self.to - self.start) * self.ease(progress)
        setattr(self.target, self.attribute, value)


class TweenGroup:
    def __init__(self) -> None:
        self.tweens: list[Tween] = []

    def add(self, tween: Tween) -> Tween:
        # A new tween on the same attribute replaces the old one, so motions never fight.
        self.cancel(tween.target, tween.attribute)
        self.tweens.append(tween)

        return tween

    def cancel(self, target: Any, attribute: str) -> None:
        kept = []
        for tween in self.tweens:
            if tween.target is not target or tween.attribute != attribute:
                kept.append(tween)

        self.tweens = kept

    def update(self, dt: float) -> None:
        running = []
        for tween in self.tweens:
            tween.update(dt)

            if not tween.is_done:
                running.append(tween)

        self.tweens = running

    def __len__(self) -> int:
        return len(self.tweens)
