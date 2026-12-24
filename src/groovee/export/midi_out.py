from pathlib import Path

import mido

from ..data.tokens import Pattern
from ..drums.vocab import BIT_TO_NOTE, N_PIECES, STEPS_PER_BAR
from ..kit import Kit, velocities

TPB = 480


def pattern_to_midi(pattern: Pattern, bpm: int, path: Path, kit: Kit | None = None) -> Path:
    """Write a looping 4/4 drum clip (channel 10, GM notes)."""
    step = TPB // 4
    vel = velocities(kit)
    events: list[tuple] = []  # (tick, order, note) order 0=off,1=on
    for i, mask in enumerate(m for bar in pattern for m in bar):
        for bit in range(N_PIECES):
            if mask & (1 << bit):
                note = BIT_TO_NOTE[bit]
                events.append((i * step, 1, note, vel[bit]))
                events.append((i * step + step // 2, 0, note, 0))
    events.sort()
    mid = mido.MidiFile(ticks_per_beat=TPB)
    tr = mido.MidiTrack()
    mid.tracks.append(tr)
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    tr.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    last = 0
    for tick, on, note, v in events:
        tr.append(mido.Message("note_on", channel=9, note=note, velocity=v, time=tick - last))
        last = tick
    total = len(pattern) * STEPS_PER_BAR * step
    tr.append(mido.MetaMessage("end_of_track", time=max(0, total - last)))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    mid.save(str(path))
    return Path(path)
