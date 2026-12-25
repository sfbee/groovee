from groovee.tap_tempo import TapTempo


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def taps(tt, clock, times):
    out = None
    for t in times:
        clock.now = t
        out = tt.tap()
    return out


def test_first_tap_gives_no_tempo_second_gives_one():
    c = Clock(); tt = TapTempo(c)
    assert taps(tt, c, [0.0]) is None
    assert taps(tt, c, [0.5]) == 120


def test_steady_taps_average_to_the_tempo():
    c = Clock(); tt = TapTempo(c)
    assert taps(tt, c, [i * (60 / 170) for i in range(8)]) == 170


def test_a_pause_starts_a_fresh_count():
    c = Clock(); tt = TapTempo(c)
    taps(tt, c, [0.0, 0.5, 1.0])
    assert taps(tt, c, [10.0]) is None          # too long since the last tap: starts over
    assert taps(tt, c, [10.4]) == 150


def test_only_the_most_recent_taps_count_so_tempo_can_drift():
    c = Clock(); tt = TapTempo(c, window=4)
    taps(tt, c, [0.0, 0.5, 1.0, 1.5, 2.0])      # 120 BPM
    t, times = 2.0, []
    for _ in range(4):
        t += 0.4; times.append(t)                # then 150 BPM
    assert taps(tt, c, times) == 150


def test_result_is_clamped_to_groovees_range():
    c = Clock(); tt = TapTempo(c)
    assert taps(tt, c, [0.0, 0.05]) == 260       # absurdly fast
    c2 = Clock(); slow = TapTempo(c2, timeout=5.0)
    assert taps(slow, c2, [0.0, 1.9]) == 60      # slower than 60 BPM


def test_reset_forgets_the_taps():
    c = Clock(); tt = TapTempo(c)
    taps(tt, c, [0.0, 0.5])
    tt.reset()
    assert taps(tt, c, [0.6]) is None
