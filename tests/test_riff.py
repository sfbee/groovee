import numpy as np
import pytest

from groovee.audio.riff import detect_onsets, riff_strengths

SR = 44100


def pluck(times, total_s, freq=110.0, amps=None, decay=6.0, length=0.25, seed=0):
    """A crude guitar: decaying harmonics plus a little noise at each time, mixed into silence."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(total_s * SR), dtype=np.float32)
    n = int(length * SR)
    t = np.arange(n) / SR
    for i, at in enumerate(times):
        amp = 0.5 if amps is None else amps[i]
        tone = sum(np.sin(2 * np.pi * freq * h * t) / h for h in (1, 2, 3, 4, 5)) * np.exp(-decay * t)
        tone = tone + 0.15 * rng.standard_normal(n) * np.exp(-40 * t)
        tone = tone * np.minimum(1.0, (n - np.arange(n)) / (0.02 * SR))  # fade out so the cut-off isn't a click
        start = int(at * SR)
        end = min(len(out), start + n)
        out[start:end] += (amp * tone[: end - start]).astype(np.float32)
    return out


LEAD = 0.25  # a real take starts with a moment of silence, after the count-in


def step_times(steps, bpm, delay=0.0, start=LEAD):
    s = 60 / bpm / 4
    return [start + st * s + delay for st in steps]


def test_silence_and_faint_noise_have_no_onsets():
    assert detect_onsets(np.zeros(SR * 2, dtype=np.float32), SR) == []
    noise = (np.random.default_rng(1).standard_normal(SR * 2) * 0.0005).astype(np.float32)
    assert detect_onsets(noise, SR) == []


def test_each_pluck_is_found_close_to_when_it_was_played():
    times = step_times([0, 2, 4, 6, 8, 10, 12, 14], 180)
    found = detect_onsets(pluck(times, 2.0), SR)
    assert len(found) == len(times)
    for (t, _), want in zip(found, times):
        assert abs(t - want) < 0.03


def test_fast_sixteenths_are_all_found():
    times = step_times(range(8), 125)  # a hit every 120 ms
    assert len(detect_onsets(pluck(times, 1.5, decay=14, length=0.12), SR)) == 8


def test_louder_hits_get_higher_strength():
    times = step_times([0, 4, 8, 12], 160)
    found = detect_onsets(pluck(times, 2.0, amps=[0.9, 0.3, 0.9, 0.3]), SR)
    s = [x for _, x in found]
    assert s[0] > s[1] and s[2] > s[3] and max(s) == pytest.approx(1.0)


def test_riff_strengths_land_on_the_right_sixteenths():
    steps = [0, 3, 6, 8, 10, 12]
    onsets = detect_onsets(pluck(step_times(steps, 170), 2.5), SR)
    r = riff_strengths(onsets, bpm=170, bars=1, start=LEAD)
    assert len(r) == 16
    assert {i for i, v in enumerate(r) if v > 0} == set(steps)


def test_a_constant_input_delay_is_corrected_rather_than_shifting_every_note():
    steps = [0, 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30]
    delay = 0.045  # more than half a sixteenth at 170 BPM
    onsets = detect_onsets(pluck(step_times(steps, 170, delay=delay), 4.0), SR)
    r = riff_strengths(onsets, bpm=170, bars=2, start=LEAD)
    assert {i for i, v in enumerate(r) if v > 0} == set(steps)


def test_start_offset_skips_the_count_in():
    bpm = 150
    bar = 4 * 60 / bpm
    # a recording whose first bar is the count-in (noise there must not count) and whose riff starts at `bar`
    audio = pluck(step_times([0, 2, 4], bpm, start=bar), 2 * bar)
    audio[: int(bar * SR)] += pluck(step_times([0, 4, 8, 12], bpm), bar, freq=330)[: int(bar * SR)]
    onsets = detect_onsets(audio, SR)
    r = riff_strengths(onsets, bpm=bpm, bars=1, start=bar)
    assert {i for i, v in enumerate(r) if v > 0} == {0, 2, 4}


def test_notes_outside_the_bars_are_ignored_and_empty_is_all_zero():
    onsets = [(0.0, 1.0), (9.0, 1.0)]
    r = riff_strengths(onsets, bpm=120, bars=1)
    assert r[0] > 0 and sum(1 for v in r if v > 0) == 1
    assert riff_strengths([], bpm=120, bars=2) == tuple([0.0] * 32)
