from dataclasses import dataclass

Pattern = tuple[tuple[int, ...], ...]  # Pattern[bar][step] = 7-bit mask

PAD, BOS, EOS = 0, 1, 2
STEP_BASE = 3
N_MASKS = 128
NONE_GENRE = STEP_BASE + N_MASKS  # 131
NONE_ARTIST = NONE_GENRE + 1  # 132
_COND_BASE = NONE_ARTIST + 1
STEPS_PER_BAR = 16
MAX_BARS = 4


@dataclass(frozen=True)
class Vocab:
    artists: tuple[str, ...]
    genres: tuple[str, ...]

    @classmethod
    def build(cls, artists, genres) -> "Vocab":
        return cls(tuple(sorted(set(artists))), tuple(sorted(set(genres))))

    def genre_id(self, name: str | None) -> int:
        if name in self.genres:
            return _COND_BASE + self.genres.index(name)
        return NONE_GENRE

    def artist_id(self, name: str | None) -> int:
        if name in self.artists:
            return _COND_BASE + len(self.genres) + self.artists.index(name)
        return NONE_ARTIST

    @property
    def size(self) -> int:
        return _COND_BASE + len(self.genres) + len(self.artists)


def encode(pattern: Pattern, artist: str | None, genre: str | None, vocab: Vocab) -> list[int]:
    steps = [STEP_BASE + m for bar in pattern for m in bar]
    return [BOS, vocab.genre_id(genre), vocab.artist_id(artist), *steps, EOS]


def decode(tokens: list[int]) -> Pattern:
    steps = [t - STEP_BASE for t in tokens if STEP_BASE <= t < STEP_BASE + N_MASKS]
    if len(steps) % STEPS_PER_BAR or not 1 <= len(steps) // STEPS_PER_BAR <= MAX_BARS:
        raise ValueError(f"expected 1 to {MAX_BARS} whole bars of 16 steps, got {len(steps)} steps")
    return tuple(tuple(steps[i:i + STEPS_PER_BAR]) for i in range(0, len(steps), STEPS_PER_BAR))
