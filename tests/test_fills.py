from statistics import median

from groovee.drums.fills import is_fill, split_core_and_fills, density
from groovee.drums.vocab import TOM_BIT

K, S, H = 1, 2, 4


def steady():
    b = [0] * 16
    for i in range(0, 16, 2):
        b[i] |= H
    b[0] |= K; b[8] |= K; b[4] |= S; b[12] |= S
    return tuple(b)


def tom_fill():
    b = list(steady())
    for i in (12, 13, 14, 15):
        b[i] |= TOM_BIT
    return tuple(b)


def spike():
    b = [K | S | H] * 16
    return tuple(b)


def test_tom_heavy_bar_is_fill():
    assert is_fill(tom_fill(), density(steady()))


def test_steady_8th_hat_bar_is_not_fill():
    assert not is_fill(steady(), density(steady()))


def test_density_spike_vs_median_is_fill():
    d = density(steady())
    b = [0] * 16
    for i in range(16):
        b[i] = H
    for i in (1, 2, 3, 5, 6):
        b[i] |= S
    b[0] |= K
    assert density(tuple(b)) > 1.5 * d
    assert is_fill(tuple(b), d)


def test_core_bars_contain_no_tom_bit():
    bars = [steady()] * 6 + [tom_fill()]
    core, fills = split_core_and_fills(bars)
    assert len(core) == 6 and fills == [tom_fill()]
    assert all(not (m & TOM_BIT) for bar in core for m in bar)
