import random

from groovee.drums.vocab import OPEN_HAT_BIT, TOM_BIT
from groovee.model.markov import MarkovModel

K, S, H, HO = 1, 2, 4, 8
GROOVE = tuple([K | H, 0, H, 0, S | H, 0, H, 0, K | H, 0, H, 0, S | H, 0, H, HO])
TOMMY = tuple([K | TOM_BIT if i % 2 == 0 else 0 for i in range(16)])


def fitted():
    m = MarkovModel()
    m.fit({"A": [(GROOVE,)] * 5 + [(TOMMY,)] * 3, "B": [(GROOVE,)] * 2})
    return m


def test_sample_shape_16_steps_per_bar():
    for bars in (1, 2):
        p = fitted().sample("A", bars, random.Random(1), allow_toms=True, allow_open_hats=True)
        assert len(p) == bars and all(len(b) == 16 for b in p)


def test_no_toms_when_disallowed():
    m = fitted()
    for seed in range(100):
        p = m.sample("A", 2, random.Random(seed), allow_toms=False, allow_open_hats=True)
        assert all(not (x & TOM_BIT) for b in p for x in b)


def test_no_open_hats_when_disallowed():
    m = fitted()
    for seed in range(50):
        p = m.sample("A", 1, random.Random(seed), allow_toms=False, allow_open_hats=False)
        assert all(not (x & OPEN_HAT_BIT) for b in p for x in b)


def test_unknown_artist_backs_off():
    p = fitted().sample("ZZZ", 1, random.Random(0), allow_toms=False, allow_open_hats=True)
    assert len(p) == 1 and any(p[0])


def test_deterministic_with_seed():
    m = fitted()
    a = m.sample("A", 1, random.Random(7), True, True)
    b = m.sample("A", 1, random.Random(7), True, True)
    assert a == b


def test_n_bars_counts_single_bar_patterns():
    m = fitted()
    assert m.n_bars("A") == 8 and m.n_bars("B") == 2 and m.n_bars("nobody") == 0
