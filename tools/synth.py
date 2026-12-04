"""Small synthesis kit for the sound tools: oscillators, noise, envelopes and filters.
All lengths are in seconds at the mixer sample rate from config/sfx.json."""

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config" / "sfx.json").read_text(encoding="utf-8"))
RATE = CONFIG["mixer"]["frequency"]


def sample_count(seconds: float) -> int:
    return int(round(seconds * RATE))


def oscillator(freq: float | np.ndarray, seconds: float, shape: str = "sine") -> np.ndarray:
    count = sample_count(seconds)
    steps = np.broadcast_to(np.asarray(freq, dtype=float), (count,))
    # Phase starts at zero so a whole-hertz tone joins up with its own start.
    cycles = (np.cumsum(steps) - steps) / RATE

    if shape == "square":
        return np.sign(np.sin(2 * np.pi * cycles))
    if shape == "saw":
        return 2.0 * (cycles % 1.0) - 1.0

    return np.sin(2 * np.pi * cycles)


def noise(seconds: float, rng: np.random.Generator) -> np.ndarray:
    return rng.uniform(-1.0, 1.0, sample_count(seconds))


def envelope(seconds: float, points: list[tuple[float, float]]) -> np.ndarray:
    """Piecewise-linear gain through (time, level) points; ADSR is one case of this."""
    times = np.arange(sample_count(seconds)) / RATE
    return np.interp(times, [point[0] for point in points], [point[1] for point in points])


def decay(seconds: float, half_life: float) -> np.ndarray:
    # A few milliseconds of fade at both ends stops clicks.
    edges = envelope(seconds, [(0, 0), (0.004, 1), (seconds * 0.9, 1), (seconds, 0)])
    times = np.arange(sample_count(seconds)) / RATE

    return 0.5 ** (times / half_life) * edges


def lowpass(signal: np.ndarray, cutoff: float | np.ndarray) -> np.ndarray:
    """One-pole low-pass; cutoff may change per sample for sweeps."""
    cutoff = np.broadcast_to(np.asarray(cutoff, dtype=float), signal.shape)
    alpha = 1.0 - np.exp(-2 * np.pi * cutoff / RATE)

    output = np.empty_like(signal)
    level = 0.0
    for index in range(len(signal)):
        level += alpha[index] * (signal[index] - level)
        output[index] = level

    return output


def bandpass(signal: np.ndarray, low: float | np.ndarray, high: float | np.ndarray) -> np.ndarray:
    return lowpass(signal, high) - lowpass(signal, low)


def periodic_noise(seconds: float, cutoff: float, rng: np.random.Generator) -> np.ndarray:
    # Filtering in the frequency domain wraps around, so the result loops without a click.
    spectrum = np.fft.rfft(noise(seconds, rng))
    frequencies = np.fft.rfftfreq(sample_count(seconds), 1 / RATE)

    spectrum[frequencies > cutoff] = 0
    return np.fft.irfft(spectrum, sample_count(seconds))


def place(buffer: np.ndarray, sound: np.ndarray, start: float) -> None:
    first = sample_count(start)
    last = min(first + len(sound), len(buffer))
    buffer[first:last] += sound[: last - first]


def note(freq: float, seconds: float, shape: str = "sine", half_life: float = 0.15) -> np.ndarray:
    return oscillator(freq, seconds, shape) * decay(seconds, half_life)


def sequence(notes: list[tuple[float, float, float]], total: float, shape: str) -> np.ndarray:
    """Notes as (start, frequency, length); each fades out inside its own length."""
    buffer = np.zeros(sample_count(total))

    for start, freq, length in notes:
        place(buffer, note(freq, length, shape, length / 3), start)

    return buffer


def bell(freq: float, seconds: float) -> np.ndarray:
    tone = np.zeros(sample_count(seconds))

    for ratio, gain in ((1.0, 1.0), (2.76, 0.4), (5.4, 0.2)):
        tone += gain * oscillator(freq * ratio, seconds)

    return tone * decay(seconds, seconds / 4)
