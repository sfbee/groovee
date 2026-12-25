"""Record a riff from the audio interface after a count-in click."""
import threading
import time

import numpy as np

try:
    import sounddevice as _sd
except Exception:  # PortAudio missing
    _sd = None

SR = 44100
BLOCK = 512
NO_AUDIO = "Groovee can't use the audio system on this Mac, so it can't listen to your guitar."
OPEN_FAILED = ("Couldn't open the audio input. Check that your interface is connected, and that Groovee is "
               "allowed to use the microphone (System Settings → Privacy & Security → Microphone).")


class RecordError(Exception):
    """A plain-English problem with recording, safe to show in the status line."""


def click_track(bpm: float, beats: int, sr: int = SR) -> np.ndarray:
    """A short click on every beat, higher and louder on the first beat of each bar."""
    beat = int(round(60.0 / bpm * sr))
    out = np.zeros(beats * beat, dtype=np.float32)
    n = int(0.03 * sr)
    t = np.arange(n) / sr
    for b in range(beats):
        first = b % 4 == 0
        click = np.sin(2 * np.pi * (1500 if first else 1000) * t) * np.exp(-t * 120) * (0.7 if first else 0.4)
        out[b * beat:b * beat + n] = click[: len(out) - b * beat]
    return out


class Recorder:
    def __init__(self, sd_module=_sd):
        self._sd = sd_module

    def devices(self) -> list[str]:
        """Names of the inputs a guitar can be plugged into."""
        if self._sd is None:
            return []
        try:
            return [d["name"] for d in self._sd.query_devices() if d["max_input_channels"] > 0]
        except Exception:
            return []

    def _resolve(self, device: str):
        """(sounddevice index or None for the default, number of input channels on it)."""
        if not device:
            return None, int(self._sd.query_devices(kind="input")["max_input_channels"])
        for i, d in enumerate(self._sd.query_devices()):
            if d["name"] == device and d["max_input_channels"] > 0:
                return i, int(d["max_input_channels"])
        raise RecordError(f"Nothing called “{device}” is plugged in. Pick another input in Settings.")

    def record(self, bpm: float, bars: int, device: str = "", channel: int = 0, count_in_bars: int = 1,
               click: bool = True, on_progress=None, sr: int = SR) -> np.ndarray:
        """Mono audio starting at the first count-in click: `count_in_bars` of count-in, then `bars` of riff."""
        if self._sd is None:
            raise RecordError(NO_AUDIO)
        beats = (count_in_bars + bars) * 4
        total = int(round(beats * 60.0 / bpm * sr))
        index, available = self._resolve(device)
        channel = max(0, min(channel, available - 1))
        chunks: list[np.ndarray] = []
        got = [0]
        done = threading.Event()

        def capture(indata, frames, time_info, status):
            if got[0] < total:
                chunks.append(np.array(indata[:, channel], dtype=np.float32))
                got[0] += frames
                if got[0] >= total:
                    done.set()

        clicks = click_track(bpm, beats, sr) if click else None
        pos = [0]

        def play(outdata, frames, time_info, status):
            outdata.fill(0)
            if clicks is not None and pos[0] < len(clicks):
                piece = clicks[pos[0]:pos[0] + frames]
                outdata[:len(piece), 0] = piece
            pos[0] += frames

        inp = out = None
        try:
            try:
                inp = self._sd.InputStream(device=index, samplerate=sr, channels=channel + 1, dtype="float32",
                                           blocksize=BLOCK, callback=capture)
                out = self._sd.OutputStream(samplerate=sr, channels=1, dtype="float32", blocksize=BLOCK,
                                            callback=play) if click else None
            except Exception as e:
                raise RecordError(OPEN_FAILED) from e
            try:
                inp.start()
                if out is not None:
                    out.start()
            except Exception as e:
                raise RecordError(OPEN_FAILED) from e
            deadline = time.monotonic() + total / sr + 3.0
            while not done.is_set() and time.monotonic() < deadline:
                done.wait(0.02)
                if on_progress:
                    on_progress(min(got[0], total) / sr)
            if not done.is_set():
                raise RecordError(OPEN_FAILED)
            if on_progress:
                on_progress(total / sr)
        finally:
            for s in (inp, out):
                if s is not None:
                    try:
                        s.stop(); s.close()
                    except Exception:
                        pass
        return np.concatenate(chunks)[:total] if chunks else np.zeros(total, dtype=np.float32)
