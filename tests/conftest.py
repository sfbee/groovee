from pathlib import Path
import mido
import pytest


def make_midi(path: Path, bars: list[list[tuple[int, int]]], tpb: int = 480, ts=(4, 4), bpm: float | None = None):
    """Write a synthetic channel-10 file. Each bar is a list of (step16, gm_note)."""
    mid = mido.MidiFile(ticks_per_beat=tpb)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    if bpm is not None:
        tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    tr.append(mido.MetaMessage("time_signature", numerator=ts[0], denominator=ts[1], time=0))
    step = tpb // 4
    bar_ticks = step * 16 if ts == (4, 4) else int(tpb * 4 * ts[0] / ts[1])
    events = []
    for b, hits in enumerate(bars):
        for s, note in hits:
            t = b * bar_ticks + s * step
            events.append((t, "on", note))
            events.append((t + max(1, step // 2), "off", note))
    events.sort(key=lambda e: (e[0], e[1] == "on"))
    last = 0
    for t, kind, note in events:
        tr.append(mido.Message("note_on" if kind == "on" else "note_off", channel=9,
                               note=note, velocity=100 if kind == "on" else 0, time=t - last))
        last = t
    mid.save(path)
    return path


@pytest.fixture
def midi_factory(tmp_path):
    def _f(name, bars, **kw):
        return make_midi(tmp_path / name, bars, **kw)
    return _f


import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
