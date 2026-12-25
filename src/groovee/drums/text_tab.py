"""Plain-text drum tab -> MIDI that Groovee can learn from. Format: docs/drum-tab-format.md."""
import re
from dataclasses import dataclass, field
from pathlib import Path

import mido

from .extract import extract_bars
from .tempo import extract_tempo
from .vocab import PIECES, STEPS_PER_BAR, note_to_bit

TPB = 480
BAR_TICKS = TPB * 4
VALID_BAR_LENGTHS = (4, 8, 16, 32)
MIN_BPM, MAX_BPM = 60, 260
DEFAULT_BPM = 120
VELOCITY = {"lower": 100, "upper": 120, "ghost": 50}

# label -> (GM note, is_hihat). On a hi-hat line "x" is closed and "o" is open.
_INSTRUMENTS = {
    **dict.fromkeys(("bd", "k", "kick", "kd"), (36, False)),
    **dict.fromkeys(("sd", "s", "sn", "snare"), (38, False)),
    **dict.fromkeys(("hh", "ch", "hat"), (42, True)),
    "oh": (46, False),
    **dict.fromkeys(("cc", "cr", "c", "crash"), (49, False)),
    **dict.fromkeys(("rd", "r", "ride"), (51, False)),
    **dict.fromkeys(("t", "tom", "lt"), (45, False)),
    "ht": (50, False), "mt": (47, False), "ft": (43, False),
}
OPEN_HAT_NOTE = 46
_LINE = re.compile(r"^([A-Za-z0-9]+)\s*\|(.*)$")
_DIRECTIVE = re.compile(r"^(tempo|time|title|repeat)\s*:\s*(.*)$", re.I)


class TabError(ValueError):
    """A problem in the tab text, worded for the person who wrote it."""


@dataclass
class TabSong:
    events: list[tuple[int, int, int]] = field(default_factory=list)  # (tick, GM note, velocity)
    tempos: list[tuple[int, float]] = field(default_factory=list)     # (tick, bpm)
    total_ticks: int = 0
    title: str = ""
    tempo_given: bool = False  # False when the default tempo was filled in


def _fail(n: int, msg: str):
    raise TabError(f"line {n}: {msg}")


def _split_blocks(text: str):
    """Yield blocks of (line number, text) separated by blank lines; comments removed."""
    block = []
    for n, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if line:
            block.append((n, line))
        elif block:
            yield block
            block = []
    if block:
        yield block


def _tempo(n: int, value: str) -> float:
    try:
        bpm = float(value)
    except ValueError:
        _fail(n, f"tempo must be a number of beats per minute, not '{value}'")
    if not MIN_BPM <= bpm <= MAX_BPM:
        _fail(n, f"tempo must be between {MIN_BPM} and {MAX_BPM} BPM")
    return bpm


def _hit(n: int, ch: str, label: str, note: int, is_hat: bool):
    """(note, velocity) for one tab character, or None for a rest."""
    if ch in "-.":
        return None
    if ch not in "xXoOg":
        _fail(n, f"'{ch}' isn't a drum hit in the {label} line. Use x, X (accent), o, O, g (ghost) or - for a rest")
    vel = VELOCITY["ghost"] if ch == "g" else VELOCITY["upper"] if ch.isupper() else VELOCITY["lower"]
    if is_hat and ch in "oO":
        return OPEN_HAT_NOTE, vel
    return note, vel


def parse_tab(text: str) -> TabSong:
    song = TabSong()
    tick = 0
    for block in _split_blocks(text):
        repeat, block_tempo, rows = 1, None, []  # rows: (line no, label, bars)
        for n, line in block:
            d = _DIRECTIVE.match(line)
            if d:
                key, value = d.group(1).lower(), d.group(2).strip()
                if key == "tempo":
                    block_tempo = (n, _tempo(n, value))
                elif key == "time":
                    if value.replace(" ", "") != "4/4":
                        _fail(n, f"Groovee only reads 4/4 drum tabs, not '{value}'")
                elif key == "title":
                    song.title = value
                else:
                    if not value.isdigit() or not 1 <= int(value) <= 64:
                        _fail(n, "repeat must be a whole number from 1 to 64")
                    repeat = int(value)
                continue
            m = _LINE.match(line)
            if not m:
                _fail(n, f"can't read '{line}'. Drum lines look like  SD|----o-------o---|")
            label = m.group(1)
            if label.lower() not in _INSTRUMENTS:
                _fail(n, f"unknown drum '{label}'. Use BD, SD, HH, OH, CC, RD, T (or HT, MT, LT, FT)")
            bars = [seg.strip() for seg in m.group(2).split("|")]
            bars = [b for b in bars if b]
            for b in bars:
                if len(b) not in VALID_BAR_LENGTHS:
                    _fail(n, f"each bar must be 4, 8, 16 or 32 characters long (this one has {len(b)})")
            rows.append((n, label, bars))
        if block_tempo:
            song.tempos.append((tick, block_tempo[1]))
        if not rows:
            continue
        first_n, _, first = rows[0]
        for n, label, bars in rows[1:]:
            if len(bars) != len(first) or any(len(a) != len(b) for a, b in zip(bars, first)):
                _fail(n, f"every drum line in a block needs the same number of bars, each the same length (check {label})")
        for rep in range(repeat):
            base = tick + rep * len(first) * BAR_TICKS
            for n, label, bars in rows:
                note, is_hat = _INSTRUMENTS[label.lower()]
                for bi, bar in enumerate(bars):
                    per = BAR_TICKS // len(bar)
                    for ci, ch in enumerate(bar):
                        hit = _hit(n, ch, label, note, is_hat)
                        if hit:
                            song.events.append((base + bi * BAR_TICKS + ci * per, hit[0], hit[1]))
        tick += repeat * len(first) * BAR_TICKS
    if tick == 0:
        raise TabError("no drum lines found. Add lines like  BD|o---------------|")
    song.total_ticks = tick
    song.tempo_given = bool(song.tempos) and song.tempos[0][0] == 0
    if not song.tempo_given:
        song.tempos.insert(0, (0, DEFAULT_BPM))
    song.events.sort()
    return song


def tab_to_midi(text: str, path: Path) -> Path:
    """Convert drum tab text into a channel-10 General MIDI file."""
    song = parse_tab(text)
    msgs: list[tuple[int, int, object]] = []  # (tick, order, message); meta first, offs before ons
    for tick, bpm in song.tempos:
        msgs.append((tick, 0, mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm))))
    msgs.append((0, 0, mido.MetaMessage("time_signature", numerator=4, denominator=4)))
    if song.title:
        msgs.append((0, 0, mido.MetaMessage("track_name", name=song.title)))
    for tick, note, vel in song.events:
        msgs.append((tick, 2, mido.Message("note_on", channel=9, note=note, velocity=vel)))
        msgs.append((tick + TPB // 8, 1, mido.Message("note_off", channel=9, note=note, velocity=0)))
    msgs.sort(key=lambda m: (m[0], m[1]))
    mid = mido.MidiFile(ticks_per_beat=TPB)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    last = 0
    for tick, _, msg in msgs:
        track.append(msg.copy(time=tick - last))
        last = tick
    track.append(mido.MetaMessage("end_of_track", time=max(0, song.total_ticks - last)))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    mid.save(str(path))
    return Path(path)


# -- MIDI -> tab -------------------------------------------------------------
BARS_PER_SECTION = 4
# (label, piece, hit character) from the top of the page to the bottom, like a printed drum tab
_ROWS = (("CC", "crash", "x"), ("RD", "ride", "x"), ("HH", "hat_closed", "x"), ("OH", "hat_open", "x"),
         ("T", "tom", "o"), ("SD", "snare", "o"), ("BD", "kick", "o"))


def parse_tab_bars(text: str) -> tuple[list[tuple[int, ...]], int | None]:
    """The tab as Groovee's bars (16 masks each) and its opening tempo (None if the tab doesn't set one).
    Velocities and tempo changes are dropped, as in midi_to_tab."""
    song = parse_tab(text)
    step = TPB // 4
    grid = [[0] * STEPS_PER_BAR for _ in range(song.total_ticks // BAR_TICKS)]
    for tick, note, _ in song.events:
        bit = note_to_bit(note)
        idx = round(tick / step)
        if bit is not None and idx // STEPS_PER_BAR < len(grid):
            grid[idx // STEPS_PER_BAR][idx % STEPS_PER_BAR] |= 1 << bit
    bpm = round(song.tempos[0][1]) if song.tempo_given else None
    return [tuple(row) for row in grid], bpm


def bars_to_tab(bars, bpm: int | None = None) -> str:
    """Drum tab text for a list of bars (16 masks each): the shared writer behind midi_to_tab and the tab editor."""
    used = [(label, bit, ch) for label, piece, ch in _ROWS
            for bit in [PIECES.index(piece)] if any(m & (1 << bit) for b in bars for m in b)]
    sections = [tuple(bars[i:i + BARS_PER_SECTION]) for i in range(0, len(bars), BARS_PER_SECTION)]
    grouped: list[tuple[tuple, int]] = []  # (section, times in a row)
    for sec in sections:
        if grouped and grouped[-1][0] == sec:
            grouped[-1] = (sec, grouped[-1][1] + 1)
        else:
            grouped.append((sec, 1))
    out = [f"tempo: {bpm}"] if bpm else []
    for sec, times in grouped:
        block = [f"repeat: {times}"] if times > 1 else []
        for label, bit, ch in used:
            cells = "|".join("".join(ch if m & (1 << bit) else "-" for m in bar) for bar in sec)
            block.append(f"{label:<2}|{cells}|")
        out.append("\n".join(block))
    return "\n\n".join(out) + "\n"


def midi_to_tab(path: Path) -> str:
    """Drum tab text for the 4/4 channel-10 bars of a MIDI file, as Groovee reads them.

    Lossy by design: it shows what Groovee learns from. Notes are placed on a 16th-note grid, velocities are
    dropped, every tom becomes T, and bars that aren't 4/4 are skipped."""
    bars = extract_bars(Path(path))
    if not bars:
        raise TabError("no 4/4 drum notes found in this file")
    return bars_to_tab(bars, extract_tempo(Path(path)))
