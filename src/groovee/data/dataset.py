from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from ..drums.extract import extract_bars
from ..drums.fills import core_flags
from ..drums.groove import is_driving
from ..library.scanner import Song
from ..settings import Settings, genre_for
from .tokens import MAX_BARS, Pattern, Vocab


@dataclass(frozen=True)
class Example:
    artist: str
    genre: str
    pattern: Pattern
    song: Path


@dataclass
class DatasetBundle:
    train: list[Example] = field(default_factory=list)
    val: list[Example] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)
    skipped: list[tuple[Path, str]] = field(default_factory=list)


def _runs(bars, flags):
    run = []
    for b, f in zip(bars, flags):
        if f:
            run.append(b)
        else:
            if run:
                yield run
            run = []
    if run:
        yield run


def song_windows(bars) -> list[Pattern]:
    out: list[Pattern] = []
    flags = [c and is_driving(b) for b, c in zip(bars, core_flags(bars))]
    for run in _runs(bars, flags):
        for n in range(1, MAX_BARS + 1):
            out.extend(tuple(run[i:i + n]) for i in range(len(run) - n + 1))
    return out


def build_dataset(songs: list[Song], settings: Settings, vocab: Vocab) -> DatasetBundle:
    bundle = DatasetBundle()
    counts: Counter = Counter()
    for i, song in enumerate(sorted(songs, key=lambda s: str(s.path))):
        bars = extract_bars(song.path)
        windows = song_windows(bars)
        if not windows:
            bundle.skipped.append((song.path, "no usable 4/4 drum bars"))
            continue
        genre = genre_for(settings, song.artist)
        target = bundle.val if i % 8 == 7 else bundle.train
        for w in windows:
            target.append(Example(song.artist, genre, w, song.path))
        counts[song.artist] += sum(1 for w in windows if len(w) == 1)
    bundle.stats = dict(counts)
    return bundle
