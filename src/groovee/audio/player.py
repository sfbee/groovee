import threading
import wave
from functools import lru_cache

import numpy as np

try:
    import sounddevice as sd
except Exception:  # PortAudio missing
    sd = None

from ..data.tokens import Pattern
from ..drums.vocab import PIECES, STEPS_PER_BAR
from ..paths import resource

SR = 44100
_GAIN = {"kick": 1.0, "snare": 0.9, "hat_closed": 0.5, "hat_open": 0.5, "crash": 0.6, "ride": 0.5, "tom": 0.9}


@lru_cache(maxsize=None)
def _sample(name: str) -> np.ndarray:
    with wave.open(str(resource("samples") / f"{name}.wav"), "rb") as w:
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
    return (raw / 32768.0).astype(np.float32)


def render(pattern: Pattern, bpm: int, sample_rate: int = SR) -> np.ndarray:
    """One loop of the pattern as mono float32. Tails wrap around so the loop is seamless."""
    n_steps = len(pattern) * STEPS_PER_BAR
    step = 60.0 / bpm / 4.0 * sample_rate
    total = int(round(n_steps * step))
    out = np.zeros(total, dtype=np.float32)
    for i, mask in enumerate(m for bar in pattern for m in bar):
        start = int(round(i * step))
        for bit, name in enumerate(PIECES):
            if mask & (1 << bit):
                s = _sample(name) * _GAIN[name]
                idx = (start + np.arange(len(s))) % total
                np.add.at(out, idx, s)
    return np.clip(out, -1.0, 1.0)


class Player:
    def __init__(self):
        self._lock = threading.Lock()
        self._buf = np.zeros(1, dtype=np.float32)
        self._pending: np.ndarray | None = None
        self._pos = 0
        self._stream = None
        self.bpm = 120

    @staticmethod
    def available() -> bool:
        try:
            return sd is not None and sd.query_devices(kind="output") is not None
        except Exception:
            return False

    def _callback(self, outdata, frames, time_info, status):
        out = outdata[:, 0]
        filled = 0
        with self._lock:
            while filled < frames:
                if self._pos >= len(self._buf):
                    self._pos = 0
                    if self._pending is not None:
                        self._buf, self._pending = self._pending, None
                n = min(frames - filled, len(self._buf) - self._pos)
                out[filled:filled + n] = self._buf[self._pos:self._pos + n]
                self._pos += n
                filled += n

    def start(self, pattern: Pattern, bpm: int) -> bool:
        if sd is None:
            return False
        self.bpm = bpm
        with self._lock:
            self._buf = render(pattern, bpm)
            self._pending = None
            self._pos = 0
        if self._stream is not None:
            return True
        try:
            self._stream = sd.OutputStream(samplerate=SR, channels=1, dtype="float32", callback=self._callback)
            self._stream.start()
            return True
        except Exception:
            self._stream = None
            return False

    def set_pattern(self, pattern: Pattern, bpm: int | None = None) -> None:
        """Swap to a new pattern at the next loop boundary."""
        with self._lock:
            self._pending = render(pattern, bpm or self.bpm)

    def stop(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop(); stream.close()
            except Exception:
                pass
