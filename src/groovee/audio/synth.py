"""Synthesized drum one-shots, rendered on demand so pitch/attack/decay can be changed live."""
from functools import lru_cache

import numpy as np

SR = 44100


def _t(sec):
    return np.arange(int(SR * sec)) / SR


def _env(x, tau):
    return np.exp(-x / tau)


def _noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def _hp(x):
    return np.concatenate([[0], np.diff(x)])


def _kick(d):
    x = _t(0.35 * d); f = 45 + 90 * np.exp(-x / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(x, 0.11 * d) + 0.15 * _hp(_noise(len(x), 1)) * _env(x, 0.005)


def _snare(d):
    x = _t(0.25 * d)
    return 0.55 * np.sin(2 * np.pi * 190 * x) * _env(x, 0.05 * d) + 0.7 * _hp(_noise(len(x), 2)) * _env(x, 0.07 * d)


def _hat_closed(d):
    x = _t(0.12 * d); return 0.6 * _hp(_hp(_noise(len(x), 3))) * _env(x, 0.025 * d)


def _hat_open(d):
    x = _t(0.4 * d); return 0.6 * _hp(_hp(_noise(len(x), 4))) * _env(x, 0.12 * d)


def _crash(d):
    x = _t(0.9 * d); return 0.5 * _hp(_hp(_noise(len(x), 5))) * _env(x, 0.35 * d)


def _ride(d):
    x = _t(0.6 * d)
    ping = sum(np.sin(2 * np.pi * f * x) for f in (3100, 4300, 5700)) / 3
    return 0.3 * ping * _env(x, 0.15 * d) + 0.25 * _hp(_hp(_noise(len(x), 6))) * _env(x, 0.2 * d)


def _tom(d):
    x = _t(0.35 * d); f = 85 + 60 * np.exp(-x / 0.05)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(x, 0.12 * d)


_BUILDERS = {"kick": _kick, "snare": _snare, "hat_closed": _hat_closed, "hat_open": _hat_open,
             "crash": _crash, "ride": _ride, "tom": _tom}


@lru_cache(maxsize=512)
def render_piece(name: str, pitch: int = 0, attack_ms: int = 0, decay: float = 1.0) -> np.ndarray:
    a = _BUILDERS[name](decay)
    if pitch:
        ratio = 2.0 ** (pitch / 12.0)
        a = np.interp(np.arange(int(len(a) / ratio)) * ratio, np.arange(len(a)), a)
    n = min(len(a), int(attack_ms / 1000 * SR))
    if n:
        a = a.copy(); a[:n] *= np.linspace(0.0, 1.0, n)
    a = a / max(1e-9, np.abs(a).max()) * 0.9
    out = a.astype(np.float32)
    out.setflags(write=False)
    return out
