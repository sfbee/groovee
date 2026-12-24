import random
import sys
from dataclasses import dataclass
from pathlib import Path

import torch

from ..data.dataset import build_dataset
from ..data.tokens import Pattern, Vocab
from ..drums.vocab import STEPS_PER_BAR
from ..library.scanner import scan
from ..settings import Settings, genre_for
from .generate import GenerationOptions, _passes, _sample_transformer
from .markov import MarkovModel
from .train import TrainedModel, train


@dataclass
class EvalReport:
    val_loss: float
    markov_val_loss: float
    rule_pass_rate: float
    near_copy_rate: float

    def __str__(self) -> str:
        return (f"transformer val loss {self.val_loss:.3f} | markov val loss {self.markov_val_loss:.3f} | "
                f"raw rule pass {self.rule_pass_rate:.0%} | raw near-copies {self.near_copy_rate:.0%}")


def rule_pass_rate(patterns: list[Pattern]) -> float:
    """Share of patterns with kick on 1 and snare on 2 and 4 of every bar."""
    return sum(_passes(p, set()) for p in patterns) / len(patterns) if patterns else 0.0


def near_copy_rate(patterns: list[Pattern], training: set[Pattern]) -> float:
    return sum(p in training for p in patterns) / len(patterns) if patterns else 0.0


def markov_val_loss(markov: MarkovModel, examples) -> float:
    total, n = 0.0, 0
    for e in examples:
        steps = [m for bar in e.pattern for m in bar]
        p1 = p2 = 0
        for i, m in enumerate(steps):
            total -= markov.step_logprob(e.artist, i % STEPS_PER_BAR, p1, p2, m)
            n += 1
            p2, p1 = p1, m
    return total / max(n, 1)


def fit_markov(bundle) -> MarkovModel:
    by_artist: dict[str, list[Pattern]] = {}
    for e in bundle.train:
        by_artist.setdefault(e.artist, []).append(e.pattern)
    mk = MarkovModel()
    mk.fit(by_artist)
    return mk


def evaluate(trained: TrainedModel, markov: MarkovModel, bundle, n_samples: int = 100) -> EvalReport:
    training = {e.pattern for e in bundle.train}
    artists = sorted({e.artist for e in bundle.train})
    rng = random.Random(0)
    raw = []
    for i in range(n_samples):
        a = rng.choice(artists)
        genre = next(e.genre for e in bundle.train if e.artist == a)
        raw.append(_sample_transformer(trained, GenerationOptions(artist=a, genre=genre, bars=1),
                                       torch.Generator().manual_seed(i)))
    return EvalReport(min(trained.history), markov_val_loss(markov, bundle.val or bundle.train),
                      rule_pass_rate(raw), near_copy_rate(raw, training))


def main(argv: list[str]) -> None:
    songs = scan([Path(a).expanduser() for a in argv]).songs
    s = Settings()
    vocab = Vocab.build({x.artist for x in songs}, {genre_for(s, x.artist) for x in songs})
    bundle = build_dataset(songs, s, vocab)
    tm = train(bundle, vocab, lambda f: None)
    print(evaluate(tm, fit_markov(bundle), bundle))


if __name__ == "__main__":
    main(sys.argv[1:])
