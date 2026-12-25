import pytest

from groovee import engine as E
from groovee.model.fit import riff_fit
from groovee.model.generate import GenerationOptions, GenerationResult
from groovee.settings import Settings

K, S, H = 1, 2, 4


def bar(kicks=(0, 8), snares=(4, 12)):
    b = [H if s % 2 == 0 else 0 for s in range(16)]
    for s in kicks:
        b[s] |= K
    for s in snares:
        b[s] |= S
    return tuple(b)


def riff(hits, bars=1):
    r = [0.0] * (16 * bars)
    for h in hits:
        r[h] = 1.0
    return tuple(r)


def test_kicks_on_the_riff_beat_a_plain_groove():
    r = riff([0, 3, 6, 8, 10, 14])
    locked = (bar(kicks=(0, 3, 6, 8, 10, 14)),)
    plain = (bar(kicks=(0, 8)),)
    assert riff_fit(locked, r) > riff_fit(plain, r)


def test_kicks_where_the_guitar_is_silent_cost_points():
    r = riff([0, 8])
    quiet = (bar(kicks=(0, 8)),)
    busy = (bar(kicks=(0, 3, 6, 8, 11, 14)),)
    assert riff_fit(quiet, r) > riff_fit(busy, r)


def test_downbeat_kicks_are_never_penalised_even_when_the_riff_rests():
    r = riff([6, 10])  # nothing on 1 or 3
    assert riff_fit((bar(kicks=(0, 8)),), r) == riff_fit((bar(kicks=()),), r)


def test_the_snare_backbeat_is_neutral():
    r = riff([4, 12])
    with_snare = (bar(),)
    assert riff_fit(with_snare, r) == riff_fit((bar(snares=(4, 12)),), r)


def test_stronger_riff_hits_matter_more():
    r = tuple(1.0 if i == 3 else 0.4 if i == 6 else 0.0 for i in range(16))
    on_strong = (bar(kicks=(0, 3, 8)),)
    on_weak = (bar(kicks=(0, 6, 8)),)
    assert riff_fit(on_strong, r) > riff_fit(on_weak, r)


def test_riff_hits_with_no_drum_under_them_are_a_small_miss():
    r = riff([0, 8, 5])
    accent = bar(kicks=(0, 8, 5))
    assert riff_fit((accent,), r) > riff_fit((bar(kicks=(0, 8)),), r)


def test_scores_every_bar_of_a_longer_riff():
    r = riff([0, 3, 8], bars=1) + riff([0, 6, 8], bars=1)
    good = (bar(kicks=(0, 3, 8)), bar(kicks=(0, 6, 8)))
    swapped = (bar(kicks=(0, 6, 8)), bar(kicks=(0, 3, 8)))
    assert riff_fit(good, r) > riff_fit(swapped, r)


def test_a_pattern_and_riff_of_different_lengths_is_an_error():
    with pytest.raises(ValueError):
        riff_fit((bar(),), riff([0], bars=2))


# -- engine picks the best candidate --------------------------------------------
def test_engine_returns_the_candidate_that_fits_the_riff_best(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path / "home"))
    eng = E.Engine(Settings())
    eng._markov = object(); eng._trained = object()  # generation itself is stubbed below
    options = [bar(kicks=(0, 8)), bar(kicks=(0, 3, 6, 8, 10, 14)), bar(kicks=(0, 2, 8, 12))]
    seeds = []

    def fake_generate(trained, markov, opts, training):
        seeds.append((opts.seed, opts.bars))
        return GenerationResult((options[len(seeds) - 1 if len(seeds) <= 3 else 0],), "transformer", [])

    monkeypatch.setattr(E, "generate", fake_generate)
    r = riff([0, 3, 6, 8, 10, 14])
    res = eng.generate_for_riff(GenerationOptions(artist=None, seed=100), r, candidates=3)
    assert res.pattern == (options[1],)
    assert len({s for s, _ in seeds}) == 3 and all(b == 1 for _, b in seeds)  # distinct seeds, bars from the riff
    assert "riff" in " ".join(res.notes).lower()
    assert list(eng._recent) == [res.pattern]  # only the winner counts as "recently played"
