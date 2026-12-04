"""Seamless loops for the sound tools: engine RPM loops, turbo whine, fuel pour and music.
Whole-hertz tones and wrap-around filtering make each loop join its own start."""

import numpy as np

from tools.synth import lowpass, oscillator, periodic_noise, sample_count, sequence


def engine_loop(level: int, rng: np.random.Generator) -> np.ndarray:
    # Whole-hertz partials repeat exactly every second, so the loop is seamless.
    base = 30 + 15 * level
    tone = np.zeros(sample_count(1.0))

    for harmonic in range(1, 7):
        tone += oscillator(base * harmonic, 1.0) / harmonic

    pulses = 0.75 + 0.25 * oscillator(base // 2, 1.0)
    return tone * pulses + 0.6 * periodic_noise(1.0, 200 + 60 * level, rng)


def turbo_whine(rng: np.random.Generator) -> np.ndarray:
    vibrato = 1800 + 20 * oscillator(5, 1.0)
    return oscillator(vibrato, 1.0) + 0.4 * oscillator(2400, 1.0)


def refuel_pour(rng: np.random.Generator) -> np.ndarray:
    bubbles = 0.7 + 0.3 * oscillator(9, 1.0)
    return periodic_noise(1.0, 1200, rng) * bubbles


def music_loop(
    beats_per_minute: int, chords: list, arpeggio: bool, rng: np.random.Generator
) -> np.ndarray:
    """Four bars of four beats; every note ends inside the loop so it repeats cleanly."""
    beat = 60 / beats_per_minute
    total = 16 * beat
    notes = []

    for bar, chord in enumerate(chords):
        if arpeggio:
            for step in range(8):
                notes.append((bar * 4 * beat + step * beat / 2, chord[step % 3] / 2, beat / 2))
        else:
            for freq in chord:
                notes.append((bar * 4 * beat, freq, 4 * beat * 0.98))

    shape = "saw" if arpeggio else "sine"
    return lowpass(sequence(notes, total, shape), 1200 if arpeggio else 2000)


MENU_CHORDS = [(262, 330, 392), (220, 262, 330), (175, 220, 262), (196, 247, 294)]
RACE_CHORDS = [(220, 262, 330), (175, 220, 262), (262, 330, 392), (196, 247, 294)]
OUTRO_CHORDS = [(175, 220, 262), (196, 247, 294), (220, 262, 330), (262, 330, 392)]


def menu_music(rng: np.random.Generator) -> np.ndarray:
    return music_loop(90, MENU_CHORDS, False, rng)


def race_music(rng: np.random.Generator) -> np.ndarray:
    return music_loop(120, RACE_CHORDS, True, rng)


def dashboard_music(rng: np.random.Generator) -> np.ndarray:
    return music_loop(100, OUTRO_CHORDS, False, rng)


MUSIC = {"menu": menu_music, "race": race_music, "dashboard": dashboard_music}
