import time
from collections import deque

MIN_BPM, MAX_BPM = 60, 260


class TapTempo:
    """Tempo from repeated taps: the average of the most recent gaps, restarting after a pause."""

    def __init__(self, clock=time.monotonic, window: int = 6, timeout: float = 2.0):
        self._clock, self._timeout = clock, timeout
        self._taps: deque[float] = deque(maxlen=window + 1)

    def reset(self):
        self._taps.clear()

    def tap(self) -> int | None:
        """Register a tap. Returns the BPM (60-260) once there are two taps, else None."""
        now = self._clock()
        if self._taps and now - self._taps[-1] > self._timeout:
            self._taps.clear()
        self._taps.append(now)
        if len(self._taps) < 2:
            return None
        gaps = [b - a for a, b in zip(self._taps, list(self._taps)[1:])]
        bpm = 60.0 / (sum(gaps) / len(gaps)) if sum(gaps) > 0 else MAX_BPM
        return round(min(MAX_BPM, max(MIN_BPM, bpm)))
