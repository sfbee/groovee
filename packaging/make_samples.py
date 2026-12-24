"""Synthesize the seven bundled drum one-shots (original sounds, no licensing issues)."""
import wave
from pathlib import Path

import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def t(sec):
    return np.arange(int(SR * sec)) / SR


def env(x, decay):
    return np.exp(-x / decay)


def hp(noise):
    return np.concatenate([[0], np.diff(noise)])


def kick():
    x = t(0.35); f = 45 + 90 * np.exp(-x / 0.03)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(x, 0.11) + 0.15 * hp(rng.standard_normal(len(x))) * env(x, 0.005)


def snare():
    x = t(0.25)
    return 0.55 * np.sin(2 * np.pi * 190 * x) * env(x, 0.05) + 0.7 * hp(rng.standard_normal(len(x))) * env(x, 0.07)


def hat(decay, dur):
    x = t(dur); return 0.6 * hp(hp(rng.standard_normal(len(x)))) * env(x, decay)


def crash():
    x = t(0.9); return 0.5 * hp(hp(rng.standard_normal(len(x)))) * env(x, 0.35)


def ride():
    x = t(0.6)
    ping = sum(np.sin(2 * np.pi * f * x) for f in (3100, 4300, 5700)) / 3
    return 0.3 * ping * env(x, 0.15) + 0.25 * hp(hp(rng.standard_normal(len(x)))) * env(x, 0.2)


def tom():
    x = t(0.35); f = 85 + 60 * np.exp(-x / 0.05)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(x, 0.12)


SAMPLES = {"kick": kick(), "snare": snare(), "hat_closed": hat(0.025, 0.12), "hat_open": hat(0.12, 0.4),
           "crash": crash(), "ride": ride(), "tom": tom()}

if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "resources" / "samples"
    out.mkdir(parents=True, exist_ok=True)
    for name, data in SAMPLES.items():
        data = data / max(1e-9, np.abs(data).max()) * 0.9
        with wave.open(str(out / f"{name}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes((data * 32767).astype("<i2").tobytes())
    print("wrote", len(SAMPLES), "samples to", out)
