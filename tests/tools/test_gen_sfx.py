import numpy as np

from tools import gen_sfx


def test_rendering_is_deterministic():
    renderer = gen_sfx.all_sounds()["road_blocked"]

    first = gen_sfx.render("road_blocked", renderer)
    second = gen_sfx.render("road_blocked", renderer)

    assert np.array_equal(first, second)


def test_sounds_are_normalized_and_finite():
    renderers = gen_sfx.all_sounds()

    for name in ("checkpoint_1", "ui_click_2", "nitro_start"):
        samples = gen_sfx.render(name, renderers[name])

        assert np.all(np.isfinite(samples))
        assert np.max(np.abs(samples)) <= gen_sfx.PEAK + 1e-9


def test_loops_are_seamless():
    renderers = gen_sfx.all_sounds()

    for name in ("engine_0", "engine_5", "turbo_whine", "refuel_pour"):
        samples = gen_sfx.render(name, renderers[name])

        # The wrap-around step must be no bigger than steps inside the loop.
        largest_step = np.max(np.abs(np.diff(samples)))
        assert abs(samples[0] - samples[-1]) <= largest_step, name


def test_music_loop_starts_and_ends_silent():
    samples = gen_sfx.render("race", gen_sfx.MUSIC["race"])

    assert abs(samples[0]) < 0.01
    assert abs(samples[-1]) < 0.01


def test_pitch_variants_exist_for_common_sounds():
    names = gen_sfx.all_sounds()

    for base in ("checkpoint", "ui_hover", "lab_visit", "nitro_pickup"):
        for number in range(1, len(gen_sfx.PITCHES) + 1):
            assert f"{base}_{number}" in names


def test_wav_written(tmp_path):
    path = tmp_path / "beep.wav"

    gen_sfx.write_wav(np.zeros(100), path)

    assert path.stat().st_size > 100
