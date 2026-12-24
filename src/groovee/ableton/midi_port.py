import threading
import time
from typing import Callable

from ..data.tokens import Pattern
from ..drums.vocab import BIT_TO_NOTE, N_PIECES, STEPS_PER_BAR
from ..kit import Kit, velocities

CH10 = 9


def _default_factory():
    import rtmidi
    return rtmidi.MidiOut()


class MidiPortSender:
    """Streams the current beat as looping MIDI on a virtual 'Groovee' port Ableton can listen to."""

    def __init__(self, out_factory: Callable = _default_factory):
        self._factory = out_factory
        self._out = None
        self._pattern: Pattern | None = None
        self._bpm = 120
        self._vel = velocities(None)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    @staticmethod
    def available() -> bool:
        try:
            import rtmidi  # noqa: F401
            return True
        except Exception:
            return False

    @property
    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def open(self, name: str = "Groovee") -> bool:
        if self._out is not None:
            return True
        try:
            out = self._factory()
            out.open_virtual_port(name)
        except Exception:
            return False
        self._out = out
        return True

    def set_kit(self, kit: Kit) -> None:
        with self._lock:
            self._vel = velocities(kit)  # picked up on the very next step

    def send_loop(self, pattern: Pattern, bpm: int) -> bool:
        if self._out is None:
            return False
        with self._lock:
            self._pattern, self._bpm = pattern, bpm
        if not self.active:
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return True

    def _wait_until(self, t: float) -> bool:
        while (now := time.perf_counter()) < t:
            if self._stop.wait(min(0.002, t - now)):
                return False
        return True

    def _run(self):
        out = self._out
        out.send_message([0xFA])  # MIDI Start, so a follower can start with us
        next_t = time.perf_counter()
        while not self._stop.is_set():
            with self._lock:
                pattern = self._pattern
            for i in range(len(pattern) * STEPS_PER_BAR):
                with self._lock:
                    bpm, vel = self._bpm, self._vel  # tempo/level changes apply from the very next step
                step_s = 60.0 / bpm / 4
                mask = pattern[i // STEPS_PER_BAR][i % STEPS_PER_BAR]
                notes = [(BIT_TO_NOTE[b], vel[b]) for b in range(N_PIECES) if mask & (1 << b)]
                events = [(k * step_s / 6, 1, [0xF8]) for k in range(6)]  # 24 clocks per beat
                events += [(0.0, 0, [0x90 | CH10, n, v]) for n, v in notes]
                events += [(step_s * 0.5, 0, [0x80 | CH10, n, 0]) for n, _ in notes]
                for offset, _, msg in sorted(events, key=lambda e: (e[0], e[1])):
                    if not self._wait_until(next_t + offset):
                        return
                    out.send_message(msg)
                next_t += step_s

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        if self._out is not None:
            if self._thread is not None:
                self._out.send_message([0xFC])  # MIDI Stop
            self._out.send_message([0xB0 | CH10, 123, 0])  # all notes off
            try:
                self._out.close_port()
            except Exception:
                pass
            self._out = None
