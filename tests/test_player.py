import numpy as np

from groovee.audio import player as P

K, S, H = 1, 2, 4


def only_kick():
    b = [0] * 16
    b[0] = K
    return (tuple(b),)


def test_render_length_matches_bpm():
    out = P.render(only_kick(), 120)
    assert abs(len(out) - 88200) <= 1 and out.dtype == np.float32


def test_two_bars_double_length():
    assert abs(len(P.render(only_kick() * 2, 120)) - 176400) <= 2


def test_render_places_kick_at_step0():
    out = P.render(only_kick(), 120)
    assert np.abs(out[:2000]).max() > 0.1


def test_silent_step_is_silent():
    out = P.render(only_kick(), 120)
    assert np.abs(out[int(0.5 * 44100):int(1.9 * 44100)]).max() < 1e-4


def test_samples_never_clip():
    full = tuple([127] * 16)
    assert np.abs(P.render((full,), 180)).max() <= 1.0


def test_player_without_device_returns_false(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no device")
    monkeypatch.setattr(P.sd, "OutputStream", boom)
    pl = P.Player()
    assert pl.start(only_kick(), 120) is False


def test_render_uses_kit_settings():
    from groovee.kit import PieceKit, default_kit
    k = default_kit(); k["kick"] = PieceKit(True, -12, 0, 1.0)
    assert not np.array_equal(P.render(only_kick(), 120), P.render(only_kick(), 120, kit=k))


def test_level_scales_built_in_loudness():
    from groovee.kit import PieceKit, default_kit
    quiet = default_kit(); quiet["kick"] = PieceKit(level=50)
    loud = P.render(only_kick(), 120); soft = P.render(only_kick(), 120, kit=quiet)
    assert 0.4 < np.abs(soft).max() / np.abs(loud).max() < 0.6
