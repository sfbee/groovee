import math
import random
from collections import Counter, defaultdict

from ..data.tokens import Pattern
from ..drums.vocab import OPEN_HAT_BIT, STEPS_PER_BAR, TOM_BIT


class MarkovModel:
    """Order-2 step sampler with back-off: artist+pos+ctx -> artist+pos -> all+pos+ctx -> all+pos."""

    def __init__(self):
        self._t: dict[tuple, Counter] = defaultdict(Counter)
        self._bars: Counter = Counter()

    def fit(self, patterns_by_artist: dict[str, list[Pattern]]) -> None:
        for artist, pats in patterns_by_artist.items():
            for pat in pats:
                if len(pat) == 1:
                    self._bars[artist] += 1
                steps = [m for bar in pat for m in bar]
                p1 = p2 = 0
                for i, m in enumerate(steps):
                    pos = i % STEPS_PER_BAR
                    for a in (artist, None):
                        self._t[(a, pos, p1, p2)][m] += 1
                        self._t[(a, pos, p1)][m] += 1
                        self._t[(a, pos)][m] += 1
                    p2, p1 = p1, m

    def n_bars(self, artist: str | None) -> int:
        return self._bars[artist] if artist is not None else sum(self._bars.values())

    def step_logprob(self, artist: str | None, pos: int, p1: int, p2: int, mask: int) -> float:
        """Smoothed log-probability of `mask` at this step, using the same back-off chain as sampling."""
        for key in (
            (artist, pos, p1, p2), (artist, pos, p1), (None, pos, p1, p2),
            (None, pos, p1), (artist, pos), (None, pos),
        ):
            c = self._t.get(key)
            if c:
                total = sum(c.values())
                return math.log((c.get(mask, 0) + 0.01) / (total + 0.01 * 128))
        return math.log(1 / 128)

    def _choose(self, artist, pos, p1, p2, rng, forbid):
        for key in (
            (artist, pos, p1, p2), (artist, pos, p1), (None, pos, p1, p2),
            (None, pos, p1), (artist, pos), (None, pos),
        ):
            c = self._t.get(key)
            if c:
                merged: Counter = Counter()
                for m, n in c.items():
                    merged[m & ~forbid] += n
                masks, weights = zip(*merged.items())
                return rng.choices(masks, weights)[0]
        return 0

    def sample(self, artist: str | None, bars: int, rng: random.Random,
               allow_toms: bool, allow_open_hats: bool) -> Pattern:
        forbid = (0 if allow_toms else TOM_BIT) | (0 if allow_open_hats else OPEN_HAT_BIT)
        known = artist if self._bars.get(artist) else None
        p1 = p2 = 0
        out = []
        for _ in range(bars * STEPS_PER_BAR):
            m = self._choose(known, len(out) % STEPS_PER_BAR, p1, p2, rng, forbid)
            out.append(m)
            p2, p1 = p1, m
        return tuple(tuple(out[i:i + STEPS_PER_BAR]) for i in range(0, len(out), STEPS_PER_BAR))
