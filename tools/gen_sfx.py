"""Renders every game sound and music loop to 16-bit mono WAV files with numpy.
Run: python -m tools.gen_sfx. Noise is seeded, so the output is the same every run."""

import wave
import zlib
from collections.abc import Callable
from pathlib import Path

import numpy as np

from tools.sfx_loops import MUSIC, engine_loop, refuel_pour, turbo_whine
from tools.synth import (
    CONFIG,
    RATE,
    ROOT,
    bandpass,
    bell,
    decay,
    envelope,
    lowpass,
    noise,
    note,
    oscillator,
    place,
    sample_count,
    sequence,
)

PITCHES = CONFIG["pitch_variants"]
SEED = 2026
PEAK = 0.8


def checkpoint(pitch: float, rng: np.random.Generator) -> np.ndarray:
    return bell(1320 * pitch, 0.35)


def nitro_pickup(pitch: float, rng: np.random.Generator) -> np.ndarray:
    buffer = sequence([(0.0, 659 * pitch, 0.12), (0.09, 988 * pitch, 0.2)], 0.45, "sine")
    place(buffer, 0.2 * note(3950 * pitch, 0.3, half_life=0.08), 0.12)
    return buffer


def ui_hover(pitch: float, rng: np.random.Generator) -> np.ndarray:
    return note(2000 * pitch, 0.03, half_life=0.008)


def ui_click(pitch: float, rng: np.random.Generator) -> np.ndarray:
    click = note(1200 * pitch, 0.05, "square", 0.01)
    return lowpass(click + 0.3 * noise(0.05, rng) * decay(0.05, 0.005), 4000)


def ui_back(pitch: float, rng: np.random.Generator) -> np.ndarray:
    sweep = np.linspace(1500, 900, sample_count(0.06)) * pitch
    return oscillator(sweep, 0.06) * decay(0.06, 0.02)


def lab_tick(base: float) -> Callable:
    def render(pitch: float, rng: np.random.Generator) -> np.ndarray:
        return note(base * pitch, 0.04, half_life=0.01)

    return render


def lab_done(rng: np.random.Generator) -> np.ndarray:
    return sequence([(0.0, 880, 0.3), (0.07, 1320, 0.3), (0.14, 1760, 0.4)], 0.6, "sine")


def thump(seconds: float = 0.2) -> np.ndarray:
    return oscillator(np.linspace(70, 40, sample_count(seconds)), seconds) * decay(seconds, 0.05)


def whoosh(seconds: float, start: float, end: float, rng: np.random.Generator) -> np.ndarray:
    center = np.geomspace(start, end, sample_count(seconds))
    shape = envelope(seconds, [(0, 0), (seconds * 0.3, 1), (seconds, 0)])
    return bandpass(noise(seconds, rng), center * 0.7, center * 1.4) * shape


def nitro_start(rng: np.random.Generator) -> np.ndarray:
    buffer = np.zeros(sample_count(0.8))
    place(buffer, thump(), 0.0)
    place(buffer, 3.0 * whoosh(0.7, 300, 3000, rng), 0.05)
    return buffer


def nitro_end(rng: np.random.Generator) -> np.ndarray:
    return 3.0 * whoosh(0.5, 2500, 300, rng)


def lap_complete(rng: np.random.Generator) -> np.ndarray:
    fanfare = sequence([(0.0, 523, 0.25), (0.2, 659, 0.25), (0.4, 784, 0.7)], 1.5, "saw")
    crowd = bandpass(noise(1.5, rng), 500, 2500) * envelope(1.5, [(0, 0), (0.6, 1), (1.5, 0)])
    return lowpass(fanfare, 3000) + 1.5 * crowd


def final_lap(rng: np.random.Generator) -> np.ndarray:
    riser = oscillator(np.linspace(200, 800, sample_count(1.5)), 1.5, "saw")
    riser = lowpass(riser, 1500) * envelope(1.5, [(0, 0), (1.3, 0.5), (1.5, 0)])
    return bell(220, 1.5) + riser


def road_blocked(rng: np.random.Generator) -> np.ndarray:
    alarm = [(0.0, 880, 0.12), (0.12, 660, 0.12), (0.24, 880, 0.12), (0.36, 660, 0.12)]
    buffer = lowpass(sequence(alarm, 0.8, "square"), 2500)
    clank = bandpass(noise(0.25, rng), 800, 3000) * decay(0.25, 0.04) * 3 + bell(410, 0.25)
    place(buffer, clank, 0.5)
    return buffer


def road_cleared(rng: np.random.Generator) -> np.ndarray:
    return sequence([(0.0, 660, 0.3), (0.08, 880, 0.3), (0.16, 1320, 0.45)], 0.65, "sine")


def reroute(rng: np.random.Generator) -> np.ndarray:
    return sequence([(0.0, 1000, 0.07), (0.13, 1000, 0.07)], 0.25, "sine")


def hiss(rng: np.random.Generator, start: float, end: float) -> np.ndarray:
    raw = noise(0.5, rng)
    sweep = np.geomspace(start, end, len(raw))
    return (raw - lowpass(raw, sweep)) * envelope(0.5, [(0, 0), (0.1, 0.6), (0.5, 0)])


def shortcut_open(rng: np.random.Generator) -> np.ndarray:
    return hiss(rng, 4000, 800)


def shortcut_close(rng: np.random.Generator) -> np.ndarray:
    return hiss(rng, 800, 4000)


def oil_spill(rng: np.random.Generator) -> np.ndarray:
    blob = oscillator(np.linspace(120, 60, sample_count(0.3)), 0.3) * decay(0.3, 0.06)
    return lowpass(noise(0.3, rng), 800) * decay(0.3, 0.05) * 3 + blob


def speed_restriction(rng: np.random.Generator) -> np.ndarray:
    buzz = oscillator(110, 0.4, "square") * envelope(0.4, [(0, 0), (0.02, 1), (0.35, 1), (0.4, 0)])
    return lowpass(buzz, 900)


def refuel_start(rng: np.random.Generator) -> np.ndarray:
    return note(90, 0.18, half_life=0.04) + lowpass(noise(0.18, rng), 600) * decay(0.18, 0.02)


def refuel_end(rng: np.random.Generator) -> np.ndarray:
    return note(2500, 0.05, half_life=0.01) + 0.4 * noise(0.05, rng) * decay(0.05, 0.004)


def fuel_low(rng: np.random.Generator) -> np.ndarray:
    return oscillator(1200, 0.15) * envelope(0.15, [(0, 0), (0.01, 1), (0.12, 1), (0.15, 0)])


def out_of_fuel(rng: np.random.Generator) -> np.ndarray:
    gate = np.repeat(rng.uniform(0, 1, 30) > 0.4, sample_count(1.2) // 30 + 1)
    sputter = oscillator(50, 1.2, "saw") * gate[: sample_count(1.2)] * decay(1.2, 0.4)

    buffer = np.zeros(sample_count(1.6))
    place(buffer, lowpass(sputter, 700), 0.0)
    place(buffer, note(55, 0.35, half_life=0.08), 1.2)
    return buffer


def countdown_low(rng: np.random.Generator) -> np.ndarray:
    return note(440, 0.2, half_life=0.08)


def countdown_high(rng: np.random.Generator) -> np.ndarray:
    return note(880, 0.4, half_life=0.15)


def race_finish(rng: np.random.Generator) -> np.ndarray:
    notes = [(0.0, 392, 0.2), (0.15, 523, 0.2), (0.3, 659, 0.2), (0.45, 784, 0.9)]
    return lowpass(sequence(notes, 1.4, "saw"), 3000)


def crowd_cheer(rng: np.random.Generator) -> np.ndarray:
    crowd = bandpass(noise(2.0, rng), 400, 3000)
    return 2.0 * crowd * envelope(2.0, [(0, 0), (0.4, 1), (1.2, 0.8), (2.0, 0)])


def applause(seconds: float, rng: np.random.Generator) -> np.ndarray:
    buffer = np.zeros(sample_count(seconds))

    for start in rng.uniform(0, seconds - 0.05, 160):
        place(buffer, bandpass(noise(0.02, rng), 1000, 4000) * decay(0.02, 0.004), start)

    return buffer * envelope(seconds, [(0, 0), (0.3, 1), (seconds, 0)])


def champion(rng: np.random.Generator) -> np.ndarray:
    chords = [(0.0, (523, 659, 784)), (0.3, (698, 880, 1047)), (0.6, (784, 988, 1175))]
    chords.append((0.9, (1047, 1319, 1568)))

    buffer = np.zeros(sample_count(3.0))
    for start, frequencies in chords:
        for freq in frequencies:
            place(buffer, 0.4 * note(freq, 0.9, "saw", 0.3), start)

    place(buffer, 8.0 * applause(2.0, rng), 1.0)
    return lowpass(buffer, 3500)


PITCHED_SOUNDS = {
    "checkpoint": checkpoint,
    "nitro_pickup": nitro_pickup,
    "ui_hover": ui_hover,
    "ui_click": ui_click,
    "ui_back": ui_back,
    "lab_visit": lab_tick(2400),
    "lab_relax": lab_tick(1400),
    "lab_swap": lab_tick(700),
}

SINGLE_SOUNDS = {
    "lab_done": lab_done,
    "nitro_start": nitro_start,
    "nitro_end": nitro_end,
    "turbo_whine": turbo_whine,
    "lap_complete": lap_complete,
    "final_lap": final_lap,
    "road_blocked": road_blocked,
    "road_cleared": road_cleared,
    "reroute": reroute,
    "shortcut_open": shortcut_open,
    "shortcut_close": shortcut_close,
    "oil_spill": oil_spill,
    "speed_restriction": speed_restriction,
    "refuel_start": refuel_start,
    "refuel_pour": refuel_pour,
    "refuel_end": refuel_end,
    "fuel_low": fuel_low,
    "out_of_fuel": out_of_fuel,
    "countdown_low": countdown_low,
    "countdown_high": countdown_high,
    "race_finish": race_finish,
    "crowd_cheer": crowd_cheer,
    "champion": champion,
}


def all_sounds() -> dict[str, Callable]:
    """File stem -> renderer taking a seeded Generator."""
    renderers = dict(SINGLE_SOUNDS)

    for name, render in PITCHED_SOUNDS.items():
        for number, pitch in enumerate(PITCHES, start=1):
            renderers[f"{name}_{number}"] = bind_pitch(render, pitch)

    for level in range(len(CONFIG["engine"]["loops"])):
        renderers[f"engine_{level}"] = bind_level(level)

    return renderers


def bind_pitch(render: Callable, pitch: float) -> Callable:
    def rendered(rng: np.random.Generator) -> np.ndarray:
        return render(pitch, rng)

    return rendered


def bind_level(level: int) -> Callable:
    def rendered(rng: np.random.Generator) -> np.ndarray:
        return engine_loop(level, rng)

    return rendered


def render(name: str, renderer: Callable) -> np.ndarray:
    # Each sound gets its own seed so adding a sound never changes the others.
    seed = SEED + zlib.crc32(name.encode())
    samples = renderer(np.random.default_rng(seed))

    peak = np.max(np.abs(samples))
    if peak > 0:
        samples = samples * (PEAK / peak)

    return samples


def write_wav(samples: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = np.clip(samples * 32767, -32768, 32767).astype("<i2")

    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(pcm.tobytes())


def main() -> None:
    for name, renderer in all_sounds().items():
        write_wav(render(name, renderer), ROOT / "assets" / "sfx" / f"{name}.wav")

    for name, renderer in MUSIC.items():
        write_wav(render(name, renderer), ROOT / "assets" / "music" / f"{name}.wav")


if __name__ == "__main__":
    main()
