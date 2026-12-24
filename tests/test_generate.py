import itertools
import time
from pathlib import Path

import pytest

from groovee.data.dataset import DatasetBundle, Example
from groovee.data.tokens import Vocab
from groovee.drums.vocab import KICK_BIT, SNARE_BIT, TOM_BIT
from groovee.model import generate as G
from groovee.model.markov import MarkovModel
from groovee.model.train import train

K, S, H = 1, 2, 4


def groove(hat_every, ghost_steps=()):
    b = [0] * 16
    for i in range(0, 16, hat_every):
        b[i] |= H
    b[0] |= K; b[8] |= K; b[4] |= S; b[12] |= S
    for g in ghost_steps:
        b[g] |= K
    return tuple(b)


def variants(hat_every):
    out = []
    for r in range(0, 4):
        for combo in itertools.combinations((2, 6, 10, 14), r):
            out.append((groove(hat_every, combo),))
    return out


A_PATS, B_PATS = variants(2), variants(4)  # A = 8th hats, B = quarter hats


@pytest.fixture(scope="module")
def world():
    vocab = Vocab.build(["A", "B"], ["g"])
    ex = [Example("A", "g", p, Path("a")) for p in A_PATS * 6] + [Example("B", "g", p, Path("b")) for p in B_PATS * 6]
    tm = train(DatasetBundle(train=ex, val=ex[::7]), vocab, lambda f: None, device="cpu",
               max_epochs=25, d_model=48, n_layers=2, n_heads=2, batch_size=32)
    mk = MarkovModel(); mk.fit({"A": A_PATS, "B": B_PATS})
    train_set = set(A_PATS) | set(B_PATS)
    return tm, mk, train_set


@pytest.fixture(autouse=True)
def small_threshold(monkeypatch):
    monkeypatch.setattr(G, "MIN_ARTIST_BARS", 5)


def opts(**kw):
    base = dict(artist="A", genre="g", bars=1, allow_fills=False, allow_toms=False, allow_open_hats=True, seed=0)
    base.update(kw)
    return G.GenerationOptions(**base)


def test_no_toms_when_not_allowed(world):
    tm, mk, ts = world
    for seed in range(60):
        r = G.generate(tm, mk, opts(seed=seed, bars=2), ts)
        assert all(not (m & TOM_BIT) for b in r.pattern for m in b)


def test_always_4_4_length(world):
    tm, mk, ts = world
    for bars in (1, 2):
        r = G.generate(tm, mk, opts(bars=bars), ts)
        assert len(r.pattern) == bars and all(len(b) == 16 for b in r.pattern)


def test_backbone_kick_on_one_snare_on_two_and_four(world):
    tm, mk, ts = world
    for seed in range(40):
        p = G.generate(tm, mk, opts(seed=seed, bars=2), ts).pattern
        assert p[0][0] & KICK_BIT
        assert all(b[4] & SNARE_BIT and b[12] & SNARE_BIT for b in p)


def test_never_returns_training_pattern(world):
    tm, mk, ts = world
    for seed in range(40):
        assert G.generate(tm, mk, opts(seed=seed), ts).pattern not in ts


def test_falls_back_to_markov_for_small_artist_with_note(world, monkeypatch):
    tm, mk, ts = world
    monkeypatch.setattr(G, "MIN_ARTIST_BARS", 10_000)
    r = G.generate(tm, mk, opts(), ts)
    assert r.source == "markov" and r.notes


def test_transformer_used_when_artist_has_enough_data(world):
    tm, mk, ts = world
    assert G.generate(tm, mk, opts(), ts).source == "transformer"


def hats(p):
    return sum(bin(m & H).count("1") for b in p for m in b)


def test_blend_changes_distribution(world):
    tm, mk, ts = world
    mean = lambda **kw: sum(hats(G.generate(tm, mk, opts(seed=s, **kw), ts).pattern) for s in range(40)) / 40
    a, b = mean(), mean(artist="B")
    mix = mean(blend_artist="B")
    assert a > b and b < mix < a


def test_same_artist_twice_blend_equals_single(world):
    tm, mk, ts = world
    for seed in range(5):
        assert G.generate(tm, mk, opts(seed=seed), ts).pattern == \
               G.generate(tm, mk, opts(seed=seed, blend_artist="A"), ts).pattern


def test_latency_under_2s(world):
    tm, mk, ts = world
    t = time.time()
    G.generate(tm, mk, opts(bars=2), ts)
    assert time.time() - t < 2


def test_fill_option_adds_snare_roll_without_toms(world):
    tm, mk, ts = world
    p = G.generate(tm, mk, opts(allow_fills=True), ts).pattern
    assert all(p[-1][i] & SNARE_BIT for i in (12, 13, 14, 15))
    assert all(not (m & TOM_BIT) for b in p for m in b)


def test_tom_roll_option_adds_toms(world):
    tm, mk, ts = world
    p = G.generate(tm, mk, opts(allow_toms=True), ts).pattern
    assert any(m & TOM_BIT for m in p[-1])


def test_untrained_without_baseline_raises(world):
    _, _, ts = world
    with pytest.raises(G.NotTrained):
        G.generate(None, None, opts(), ts)


def test_untrained_with_baseline_uses_markov(world):
    _, mk, ts = world
    assert G.generate(None, mk, opts(), ts).source == "markov"


def test_generated_bars_are_driving_with_timekeeping(world):
    from groovee.drums.groove import is_driving
    tm, mk, ts = world
    for seed in range(30):
        p = G.generate(tm, mk, opts(seed=seed, bars=2), ts).pattern
        assert all(is_driving(b) for b in p)


def test_make_novel_keeps_pattern_driving_even_with_minimal_hats():
    from groovee.drums.groove import is_driving
    import random
    b = list(groove(4)); b[0] &= ~H; b[4] &= ~H; b[8] &= ~H; b[12] &= ~H
    for i in (0, 2, 6, 10): b[i] |= H
    base = (tuple(b),)  # exactly 4 hat hits, three on off-backbone steps: toggling them off breaks timekeeping
    for seed in range(100):
        out = G._make_novel(base, {base}, random.Random(seed), 0)
        assert out != base and all(is_driving(b) for b in out)


def test_up_to_four_bars(world):
    from groovee.drums.groove import is_driving
    tm, mk, ts = world
    for bars in (1, 2, 3, 4):
        for seed in range(5):
            p = G.generate(tm, mk, opts(bars=bars, seed=seed), ts).pattern
            assert len(p) == bars and all(len(b) == 16 and is_driving(b) for b in p)


def test_disabled_pieces_never_appear(world):
    tm, mk, ts = world
    for disabled in (K, S, H, K | S):
        for seed in range(15):
            r = G.generate(tm, mk, opts(seed=seed, bars=2, disabled_bits=disabled, allow_fills=True), ts)
            assert all(not (m & disabled) for b in r.pattern for m in b)
            assert len(r.pattern) == 2


def test_hats_disabled_still_keeps_time_with_ride(world):
    from groovee.drums.groove import is_driving
    tm, mk, ts = world
    for seed in range(15):
        p = G.generate(tm, mk, opts(seed=seed, disabled_bits=H | 8), ts).pattern
        assert all(is_driving(b, disabled=H | 8) for b in p) and any(m & 32 for m in p[0])


# -- tom groove: the toms carry the pulse instead of the hats ------------------
HAT_BITS = 4 | 8 | 32  # closed hat, open hat, ride


def test_tom_groove_moves_the_timekeeping_onto_the_toms(world):
    tm, mk, train_set = world
    plain = G.generate(tm, mk, opts(bars=2), train_set).pattern
    toms = G.generate(tm, mk, opts(bars=2, tom_groove=True), train_set).pattern
    for pb, tb in zip(plain, toms):
        for p, t in zip(pb, tb):
            assert t & ~(HAT_BITS | TOM_BIT) == p & ~(HAT_BITS | TOM_BIT)  # kick, snare, crash untouched
            assert not t & HAT_BITS
            assert bool(t & TOM_BIT) == bool(p & HAT_BITS)  # a tom wherever a hat was
    assert sum(1 for b in toms for s in b if s & TOM_BIT) >= 4


def test_tom_groove_is_a_pulse_not_a_roll(world):
    tm, mk, train_set = world
    bar = G.generate(tm, mk, opts(tom_groove=True), train_set).pattern[0]
    assert any(not bar[s] & TOM_BIT for s in range(16))  # gaps between toms: it is a groove
    assert bar[0] & KICK_BIT and bar[4] & SNARE_BIT and bar[12] & SNARE_BIT


def test_tom_groove_ignored_when_tom_is_switched_off_in_the_kit(world):
    tm, mk, train_set = world
    pat = G.generate(tm, mk, opts(tom_groove=True, disabled_bits=TOM_BIT), train_set).pattern
    assert not any(s & TOM_BIT for b in pat for s in b)
    assert any(s & HAT_BITS for b in pat for s in b)


def test_tom_groove_still_works_when_the_hats_are_switched_off(world):
    """'Only kick, tom and snare': the toms must carry the pulse (not the snare, which used to take over)."""
    tm, mk, train_set = world
    off = 4 | 8 | 16 | 32  # closed hat, open hat, crash, ride
    for seed in range(5):
        bar = G.generate(tm, mk, opts(tom_groove=True, disabled_bits=off, seed=seed), train_set).pattern[0]
        assert not any(s & off for s in bar)
        assert sum(1 for s in bar if s & TOM_BIT) >= 4
        snares = [i for i, s in enumerate(bar) if s & SNARE_BIT]
        assert 4 in snares and 12 in snares and len(snares) <= 3  # backbeat, not snare 8ths
        assert bar[0] & KICK_BIT
