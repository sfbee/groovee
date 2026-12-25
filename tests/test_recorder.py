import numpy as np
import pytest

from groovee.audio.recorder import RecordError, Recorder, click_track

SR = 44100


def test_click_track_has_a_louder_click_on_each_bar_start():
    c = click_track(bpm=120, beats=8, sr=SR)
    beat = SR // 2
    assert len(c) == 8 * beat
    peaks = [float(np.abs(c[i * beat:i * beat + 800]).max()) for i in range(8)]
    assert peaks[0] > peaks[1] and peaks[4] > peaks[5]
    assert peaks[0] == pytest.approx(peaks[4]) and float(np.abs(c[beat + 3000:2 * beat]).max()) < 0.01  # silence between clicks


class FakeInputStream:
    """Feeds a canned recording to the callback the moment it is started."""
    last = None

    def __init__(self, audio, **kw):
        self.kw, self.audio = kw, audio
        FakeInputStream.last = self

    def start(self):
        cb, a = self.kw["callback"], self.audio
        for i in range(0, len(a), 512):
            chunk = a[i:i + 512]
            cb(chunk.reshape(-1, self.kw["channels"]) if chunk.ndim == 1 else chunk, len(chunk), None, None)

    def stop(self): pass
    def close(self): pass


class FakeOutputStream:
    last = None

    def __init__(self, **kw):
        self.kw, self.played = kw, []
        FakeOutputStream.last = self

    def start(self):
        out = np.zeros((SR // 4, 1), dtype=np.float32)
        self.kw["callback"](out, len(out), None, None)
        self.played = out.copy()

    def stop(self): pass
    def close(self): pass


class FakeSD:
    def __init__(self, devices, fail=False, audio=None):
        self._devices, self.fail, self.audio = devices, fail, audio
        self.opened = {}

    def query_devices(self, device=None, kind=None):
        if kind == "input":
            return next(d for d in self._devices if d["max_input_channels"] > 0)
        return self._devices

    def InputStream(self, **kw):
        if self.fail:
            raise OSError("no device")
        self.opened = kw
        n = kw["channels"]
        total = int(self.audio_s * SR)
        audio = np.zeros((total, n), dtype=np.float32)
        audio[:, n - 1] = self.audio if self.audio is not None else 0.25
        return FakeInputStream(audio, **kw)

    def OutputStream(self, **kw):
        return FakeOutputStream(**kw)


DEVICES = [
    {"name": "MacBook Speakers", "max_input_channels": 0, "max_output_channels": 2},
    {"name": "Scarlett 2i2", "max_input_channels": 2, "max_output_channels": 2},
    {"name": "MacBook Microphone", "max_input_channels": 1, "max_output_channels": 0},
]


def recorder(**kw):
    sd = FakeSD(DEVICES, **kw)
    sd.audio_s = 6.0
    return Recorder(sd_module=sd), sd


def test_lists_only_devices_that_can_record():
    r, _ = recorder()
    assert r.devices() == ["Scarlett 2i2", "MacBook Microphone"]


def test_records_the_chosen_interface_and_channel_and_returns_mono():
    r, sd = recorder()
    audio = r.record(bpm=120, bars=1, device="Scarlett 2i2", channel=1, count_in_bars=1)
    assert audio.ndim == 1 and audio.dtype == np.float32
    assert len(audio) == 4 * SR                     # a count-in bar plus one bar at 120 BPM is 4 s, trimmed to exactly that
    assert audio[0] == pytest.approx(0.25)          # channel 2 (index 1) was the one picked
    assert sd.opened["channels"] == 2 and sd.opened["device"] == 1


def test_an_unknown_or_blank_device_name():
    r, sd = recorder()
    r.record(bpm=120, bars=1, device="")
    assert sd.opened["device"] is None  # default input
    with pytest.raises(RecordError, match="Nothing called"):
        r.record(bpm=120, bars=1, device="Nope")


def test_channel_is_clamped_to_what_the_device_has():
    r, sd = recorder()
    r.record(bpm=120, bars=1, device="MacBook Microphone", channel=5)
    assert sd.opened["channels"] == 1


def test_plays_a_count_in_click_while_recording_unless_turned_off():
    r, sd = recorder()
    r.record(bpm=120, bars=1)
    assert float(np.abs(FakeOutputStream.last.played).max()) > 0.1
    FakeOutputStream.last = None
    r.record(bpm=120, bars=1, click=False)
    assert FakeOutputStream.last is None  # no click stream was opened


def test_a_failure_to_open_the_input_is_a_plain_message():
    r, _ = recorder(fail=True)
    with pytest.raises(RecordError, match="Microphone"):
        r.record(bpm=120, bars=1)


def test_no_audio_library_is_a_plain_message():
    with pytest.raises(RecordError, match="audio"):
        Recorder(sd_module=None).record(bpm=120, bars=1)
    assert Recorder(sd_module=None).devices() == []


def test_progress_reports_seconds_recorded():
    r, _ = recorder()
    seen = []
    r.record(bpm=120, bars=1, on_progress=seen.append)
    assert seen and seen[-1] >= seen[0]
