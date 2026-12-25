import random
import threading
from dataclasses import replace
from collections import defaultdict, deque
from statistics import median
from typing import Callable

from .data.dataset import build_dataset
from .drums.tempo import extract_tempo
from .kit import disabled_mask, kit_from_dict
from .data.tokens import Pattern, Vocab
from .library.scanner import ScanResult, Song, scan
from .model import train as train_mod
from .model.evaluate import fit_markov
from .model.fit import riff_fit
from .model.generate import GenerationOptions, GenerationResult, NotTrained, generate
from .model.markov import MarkovModel
from .model.train import library_fingerprint, train
from .settings import Settings, genre_for


IDIOM_MIN_SONGS = 3  # a groove found in this many songs is a shared idiom, not any one song's riff


def distinctive_patterns(examples) -> set[Pattern]:
    """Patterns from fewer than IDIOM_MIN_SONGS songs: copying these would lift from specific songs."""
    songs_by_pattern: dict[Pattern, set] = defaultdict(set)
    for e in examples:
        songs_by_pattern[e.pattern].add(e.song)
    return {p for p, songs in songs_by_pattern.items() if len(songs) < IDIOM_MIN_SONGS}


class Engine:
    """Qt-free core: scan libraries, train/cached model, generate patterns."""

    def __init__(self, settings: Settings, train_kwargs: dict | None = None):
        self.settings = settings
        self._train_kwargs = train_kwargs or {}
        self._lock = threading.Lock()
        self.songs: list[Song] = []
        self.warnings: list[str] = []
        self.skipped: list[tuple] = []
        self.message = "Add a folder of MIDI files to get started."
        self._trained = None
        self._markov: MarkovModel | None = None
        self._training_patterns: set[Pattern] = set()
        self._artists: list[str] = []
        self._genres: list[str] = []
        self._fingerprint = ""
        self._tempos: dict[str, list[int]] = {}
        self._recent: deque = deque(maxlen=8)  # don't hand back the same beat twice in a row

    # -- library -------------------------------------------------------
    def refresh_library(self) -> ScanResult:
        res = scan(list(self.settings.library_paths))
        self.songs, self.warnings = res.songs, res.warnings
        if not self.settings.library_paths:
            self.message = "Add a folder of MIDI files to get started."
        elif not self.songs:
            self.message = "No MIDI files found in your folder(s). Add a folder with .mid files."
        return res

    @property
    def ready(self) -> bool:
        return self._trained is not None

    @property
    def can_generate(self) -> bool:
        return self._trained is not None or self._markov is not None

    def artists(self) -> list[str]:
        return list(self._artists)

    def genres(self) -> list[str]:
        return list(self._genres)

    # -- training ------------------------------------------------------
    def ensure_trained(self, progress: Callable[[float], None]) -> None:
        with self._lock:
            self._ensure_trained(progress)

    def _ensure_trained(self, progress):
        if not self.songs:
            self._trained = self._markov = None
            self._artists, self._genres = [], []
            return
        fp = library_fingerprint(self.songs, self.settings.artist_genres)
        if fp == self._fingerprint and self._trained is not None:
            progress(1.0)
            return
        self._tempos = {}
        for song in self.songs:
            bpm = extract_tempo(song.path)
            if bpm:
                self._tempos.setdefault(song.artist, []).append(bpm)
        self.message = "Learning your drummers…"
        genres = {genre_for(self.settings, s.artist) for s in self.songs}
        vocab = Vocab.build({s.artist for s in self.songs}, genres)
        bundle = build_dataset(self.songs, self.settings, vocab)
        self.skipped = list(bundle.skipped)
        if not (bundle.train or bundle.val):
            self._trained = self._markov = None
            self._artists, self._genres = [], []
            self.message = "None of those MIDI files had usable 4/4 drum parts."
            return
        # quick baseline is usable immediately, while the transformer finishes
        self._markov = fit_markov(bundle)
        self._training_patterns = distinctive_patterns(bundle.train + bundle.val)
        self._artists = sorted(bundle.stats)
        self._genres = sorted(g for g in genres if g != "unknown")
        cached = train_mod.load()
        if cached is not None and cached.fingerprint == fp:
            self._trained = cached
            progress(1.0)
        else:
            tm = train(bundle, vocab, progress, fingerprint=fp, **self._train_kwargs)
            train_mod.save(tm)
            self._trained = tm
        self._fingerprint = fp
        self.message = f"Ready: learned from {len(self.songs) - len(self.skipped)} songs by {len(self._artists)} artists."

    def suggested_bpm(self, style: str | None) -> int | None:
        """Typical tempo (median of the songs' own tempos) for an artist or genre, within 60-260."""
        if not style:
            return None
        if style in self._tempos:
            vals = self._tempos[style]
        else:
            vals = [b for a, bs in self._tempos.items() if genre_for(self.settings, a) == style for b in bs]
        return min(260, max(60, round(median(vals)))) if vals else None

    # -- generation ----------------------------------------------------
    def make_options(self, style: str | None, blend: str | None = None, **overrides) -> GenerationOptions:
        def split(name):
            if name in self._artists or (name and name not in self._genres):
                return name, genre_for(self.settings, name) if name else None
            return None, name
        artist, genre = split(style) if style else (None, None)
        b_artist, b_genre = split(blend) if blend else (None, None)
        base = dict(artist=artist, genre=genre, blend_artist=b_artist, blend_genre=b_genre,
                    bars=self.settings.bars, allow_fills=self.settings.allow_fills,
                    allow_toms=self.settings.allow_toms, tom_groove=self.settings.tom_groove,
                    allow_open_hats=self.settings.allow_open_hats,
                    disabled_bits=disabled_mask(kit_from_dict(self.settings.kit)))
        base.update(overrides)
        return GenerationOptions(**base)

    def generate(self, opts: GenerationOptions) -> GenerationResult:
        if not self.can_generate:
            raise NotTrained("Groovee is still learning your library.")
        result = generate(self._trained, self._markov, opts, self._training_patterns | set(self._recent))
        self._recent.append(result.pattern)
        return result

    def generate_for_riff(self, opts: GenerationOptions, riff: tuple[float, ...], candidates: int = 24) -> GenerationResult:
        """Write several beats in the chosen style and keep the one whose kick locks best to the guitar riff.
        The riff's length sets the number of bars."""
        if not self.can_generate:
            raise NotTrained("Groovee is still learning your library.")
        bars = max(1, min(4, len(riff) // 16))
        riff = tuple(riff[: bars * 16])
        base = opts.seed if opts.seed is not None else random.randrange(2 ** 31)
        avoid = self._training_patterns | set(self._recent)
        best = None
        for i in range(candidates):
            res = generate(self._trained, self._markov, replace(opts, bars=bars, seed=base + i * 7919), avoid)
            score = riff_fit(res.pattern, riff)
            if best is None or score > best[0]:
                best = (score, res)
        result = best[1]
        self._recent.append(result.pattern)
        return GenerationResult(result.pattern, result.source, list(result.notes) + ["Matched to your riff."])
