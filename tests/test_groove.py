from groovee.drums.groove import add_timekeeping, is_driving

K, S, H, HO, CR, RD = 1, 2, 4, 8, 16, 32


def bar(kick=(0, 8), snare=(4, 12), hat=range(0, 16, 2), extra=None):
    b = [0] * 16
    for i in kick: b[i] |= K
    for i in snare: b[i] |= S
    for i in hat: b[i] |= H
    return tuple(b)


def test_steady_rock_beat_is_driving():
    assert is_driving(bar())


def test_missing_backbone_snare_is_not_driving():
    assert not is_driving(bar(snare=(4,)))
    assert not is_driving(bar(snare=(2, 6, 10, 14)))


def test_no_kick_on_one_is_not_driving():
    assert not is_driving(bar(kick=(8,)))


def test_crash_only_timekeeping_is_not_driving():
    b = [0] * 16
    b[0] |= K | CR; b[4] |= S; b[12] |= S
    for i in range(2, 16, 2): b[i] |= CR
    assert not is_driving(tuple(b))


def test_ride_counts_as_timekeeper():
    b = list(bar(hat=()))
    for i in range(0, 16, 2): b[i] |= RD
    assert is_driving(tuple(b))


def test_add_timekeeping_makes_sparse_bar_driving_without_removing_hits():
    sparse = bar(hat=())
    fixed = add_timekeeping(sparse)
    assert is_driving(fixed) and all((f & s) == s for f, s in zip(fixed, sparse))


def test_snare_roll_at_end_of_bar_is_not_driving():
    b = list(bar())
    b[14] |= S; b[15] |= S
    assert not is_driving(tuple(b))


def test_isolated_ghost_snare_is_still_driving():
    b = list(bar())
    b[15] |= S
    assert is_driving(tuple(b))
