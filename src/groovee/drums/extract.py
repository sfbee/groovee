import math
from pathlib import Path

import mido

from .vocab import STEPS_PER_BAR, note_to_bit


def extract_bars(path: Path) -> list[tuple[int, ...]]:
    """4/4 drum bars (16 masks each) from a MIDI file. Never raises on bad files."""
    try:
        mid = mido.MidiFile(str(path))
        tpb = mid.ticks_per_beat
        if tpb <= 0:
            return []
        hits: list[tuple[int, int]] = []
        sigs: list[tuple[int, int, int]] = []
        notes_seen: dict[int, int] = {}
        for track in mid.tracks:
            t = 0
            for msg in track:
                t += msg.time
                if msg.type == "time_signature":
                    sigs.append((t, msg.numerator, msg.denominator))
                elif msg.type == "note_on" and msg.velocity > 0 and msg.channel == 9:
                    bit = note_to_bit(msg.note)
                    if bit is not None:
                        hits.append((t, bit))
                        notes_seen[msg.note] = notes_seen.get(msg.note, 0) + 1
    except Exception:
        return []
    if not hits:
        return []
    # Songsterr often exports the timekeeping hi-hat as GM 46 (open). If a file's 46s outnumber its
    # 42/44s, treat them as the closed hat so "open hat" stays an accent, not the main hat.
    if notes_seen.get(46, 0) > notes_seen.get(42, 0) + notes_seen.get(44, 0):
        hits = [(t, 2 if b == 3 else b) for t, b in hits]
    sigs.sort()
    if not sigs or sigs[0][0] > 0:
        sigs.insert(0, (0, 4, 4))
    # collapse same-tick changes: last wins
    segs: list[tuple[int, int, int]] = []
    for s in sigs:
        if segs and segs[-1][0] == s[0]:
            segs[-1] = s
        else:
            segs.append(s)
    last_tick = max(t for t, _ in hits)
    step_ticks = tpb / 4
    out: list[tuple[int, ...]] = []
    for i, (start, num, den) in enumerate(segs):
        end = segs[i + 1][0] if i + 1 < len(segs) else last_tick + 1
        if (num, den) != (4, 4) or end <= start:
            continue
        seg_hits = [(t, b) for t, b in hits if start <= t < end]
        if not seg_hits:
            continue
        n_bars = math.ceil((end - start) / (step_ticks * STEPS_PER_BAR))
        grid = [[0] * STEPS_PER_BAR for _ in range(n_bars + 1)]
        for t, bit in seg_hits:
            idx = round((t - start) / step_ticks)
            bar, step = divmod(idx, STEPS_PER_BAR)
            if bar < len(grid):
                grid[bar][step] |= 1 << bit
        used = max(i for i, row in enumerate(grid) if any(row)) + 1
        out.extend(tuple(row) for row in grid[:used])
    return out
