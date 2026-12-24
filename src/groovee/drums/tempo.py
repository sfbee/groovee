from collections import defaultdict
from pathlib import Path

import mido


def extract_tempo(path: Path) -> int | None:
    """The tempo (BPM, rounded) a file spends the most time at; None if it has no tempo event."""
    try:
        mid = mido.MidiFile(str(path))
        events: list[tuple[int, int]] = []
        end = 0
        for track in mid.tracks:
            t = 0
            for msg in track:
                t += msg.time
                if msg.type == "set_tempo":
                    events.append((t, msg.tempo))
            end = max(end, t)
    except Exception:
        return None
    if not events:
        return None
    events.sort()
    weight: dict[int, int] = defaultdict(int)
    for i, (tick, tempo) in enumerate(events):
        nxt = events[i + 1][0] if i + 1 < len(events) else max(end, tick + 1)
        weight[round(mido.tempo2bpm(tempo))] += nxt - tick
    return max(weight, key=weight.get)
