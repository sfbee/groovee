import threading
import time
from typing import Callable

from ..data.tokens import Pattern
from ..drums.vocab import BIT_TO_NOTE, N_PIECES, STEPS_PER_BAR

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

    def _run(self):
        out = self._out
        t0 = time.perf_counter()
        step_no = 0
        while not self._stop.is_set():
            with self._lock:
                pattern, bpm = self._pattern, self._bpm
            step_s = 60.0 / bpm / 4
            n = len(pattern) * STEPS_PER_BAR
            for i in range(n):
                if self._stop.is_set():
                    return
                target = t0 + step_no * step_s
                while (now := time.perf_counter()) < target:
                    if self._stop.wait(min(0.002, target - now)):
                        return
                mask = pattern[i // STEPS_PER_BAR][i % STEPS_PER_BAR]
                notes = [BIT_TO_NOTE[b] for b in range(N_PIECES) if mask & (1 << b)]
                for note in notes:
                    out.send_message([0x90 | CH10, note, 100])
                if notes:
                    off_at = target + step_s * 0.5
                    while time.perf_counter() < off_at and not self._stop.is_set():
                        time.sleep(0.001)
                    for note in notes:
                        out.send_message([0x80 | CH10, note, 0])
                step_no += 1
            # pick up a new pattern/tempo at the loop boundary
            with self._lock:
                if self._pattern is not pattern or self._bpm != bpm:
                    t0 = time.perf_counter() - 0
                    step_no = 0

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        if self._out is not None:
            self._out.send_message([0xB0 | CH10, 123, 0])  # all notes off
            try:
                self._out.close_port()
            except Exception:
                pass
            self._out = None
