import numpy as np

from groovee.audio.synth import render_piece
from groovee.drums.vocab import PIECES


def test_every_piece_renders_audible_bounded_audio():
    for name in PIECES:
        a = render_piece(name)
        assert a.dtype == np.float32 and len(a) > 1000 and 0.1 < np.abs(a).max() <= 1.0


def test_pitch_up_is_shorter_and_down_is_longer():
    base = len(render_piece("tom"))
    assert len(render_piece("tom", pitch=12)) < base < len(render_piece("tom", pitch=-12))


def test_attack_fades_in():
    sharp, soft = render_piece("snare"), render_piece("snare", attack_ms=30)
    assert np.abs(soft[:200]).max() < 0.2 * np.abs(sharp[:200]).max()


def test_longer_decay_has_more_late_energy():
    short, long_ = render_piece("snare", decay=0.5), render_piece("snare", decay=2.0)
    late = slice(int(0.3 * 44100), None)
    assert np.sum(long_[late] ** 2) > 5 * np.sum(short[late] ** 2) + 1e-6
    assert len(long_) > len(short)


def test_deterministic():
    assert np.array_equal(render_piece("hat_open", pitch=3), render_piece("hat_open", pitch=3))
