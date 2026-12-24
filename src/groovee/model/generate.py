import random
from dataclasses import dataclass, field, replace

import torch

from ..data.tokens import BOS, N_MASKS, STEP_BASE, Pattern, decode
from ..drums.groove import add_timekeeping, is_driving
from ..drums.vocab import KICK_BIT, OPEN_HAT_BIT, SNARE_BIT, STEPS_PER_BAR, TOM_BIT
from .markov import MarkovModel
from .train import TrainedModel

MIN_ARTIST_BARS = 200
MAX_TRIES = 20
_BACKBONE_STEPS = (0, 4, 8, 12)


class NotTrained(Exception):
    """No model or baseline is ready yet."""


@dataclass
class GenerationOptions:
    artist: str | None = None
    genre: str | None = None
    blend_artist: str | None = None
    blend_genre: str | None = None
    bars: int = 1
    allow_fills: bool = False
    allow_toms: bool = False
    tom_groove: bool = False  # toms carry the pulse instead of the hats
    allow_open_hats: bool = True
    temperature: float = 0.9
    seed: int | None = None
    disabled_bits: int = 0  # kit pieces the user switched off


@dataclass
class GenerationResult:
    pattern: Pattern
    source: str  # "transformer" | "markov"
    notes: list[str] = field(default_factory=list)


def _forbidden(opts: GenerationOptions) -> int:
    # Tom hits come only from the explicit tom-roll option, never from the sampler.
    return TOM_BIT | (0 if opts.allow_open_hats else OPEN_HAT_BIT) | opts.disabled_bits


def _sample_transformer(tm: TrainedModel, opts: GenerationOptions, gen: torch.Generator) -> Pattern:
    v = tm.vocab
    prefixes = [[BOS, v.genre_id(opts.genre), v.artist_id(opts.artist)]]
    if opts.blend_artist or opts.blend_genre:
        other = [BOS, v.genre_id(opts.blend_genre or opts.genre), v.artist_id(opts.blend_artist or opts.artist)]
        if other != prefixes[0]:
            prefixes.append(other)
    forbid = _forbidden(opts)
    block = torch.full((v.size,), float("-inf"))
    for m in range(N_MASKS):
        if not (m & forbid):
            block[STEP_BASE + m] = 0.0
    ids = torch.tensor(prefixes)
    with torch.no_grad():
        for _ in range(opts.bars * STEPS_PER_BAR):
            logp = torch.log_softmax(tm.model(ids)[:, -1, :], dim=-1).mean(0) + block
            probs = torch.softmax(logp / max(opts.temperature, 1e-3), dim=-1)
            tok = torch.multinomial(probs, 1, generator=gen).item()
            ids = torch.cat([ids, torch.full((ids.shape[0], 1), tok)], dim=1)
    return decode(ids[0].tolist())


def _strip(p: Pattern, disabled: int) -> Pattern:
    return tuple(tuple(m & ~disabled for m in b) for b in p) if disabled else p


def _passes(p: Pattern, training: set[Pattern], disabled: int = 0) -> bool:
    return all(is_driving(bar, disabled) for bar in p) and p not in training


def _repair(p: Pattern, disabled: int = 0) -> Pattern:
    bars = [list(b) for b in p]
    for b in bars:
        b[0] |= KICK_BIT & ~disabled
        b[4] |= SNARE_BIT & ~disabled
        b[12] |= SNARE_BIT & ~disabled
        for i in range(STEPS_PER_BAR):  # break up snare rolls: drop off-backbone snares touching another snare
            near = (i > 0 and b[i - 1] & SNARE_BIT) or (i < STEPS_PER_BAR - 1 and b[i + 1] & SNARE_BIT)
            if i not in (4, 12) and b[i] & SNARE_BIT and near:
                b[i] &= ~SNARE_BIT
    return _strip(tuple(add_timekeeping(tuple(b), disabled) for b in bars), disabled)


def _make_novel(p: Pattern, training: set[Pattern], rng: random.Random, forbid: int) -> Pattern:
    """Toggle an off-backbone kick/hat until the pattern is not a training copy."""
    spots = [(bi, s) for bi in range(len(p)) for s in range(STEPS_PER_BAR) if s not in _BACKBONE_STEPS]
    for attempt in range(500):
        bars = [list(b) for b in p]
        for _ in range(1 + (attempt > 50)):  # change as little as possible
            bi, s = rng.choice(spots)
            bars[bi][s] ^= rng.choice((KICK_BIT, 1 << 2))
        cand = tuple(tuple(m & ~forbid for m in b) for b in bars)
        if cand not in training and all(is_driving(b, forbid) for b in cand):
            return cand
    return p


def _apply_fill(p: Pattern, allow_toms: bool, disabled: int = 0) -> Pattern:
    use_toms = allow_toms and not disabled & TOM_BIT
    if not use_toms and disabled & SNARE_BIT:
        return p  # nothing left to fill with
    bars = [list(b) for b in p]
    for s in (13, 14, 15):
        bars[-1][s] = TOM_BIT if use_toms else SNARE_BIT
    return tuple(tuple(b) for b in bars)


TIMEKEEPING_BITS = (1 << 2) | OPEN_HAT_BIT | (1 << 5)  # closed hat, open hat, ride


def _apply_tom_groove(p: Pattern, disabled: int = 0) -> Pattern:
    """Move the hat/ride pulse onto the tom, keeping kick, snare and crash where they are."""
    if disabled & TOM_BIT:
        return p
    return tuple(tuple((m & ~TIMEKEEPING_BITS) | (TOM_BIT if m & TIMEKEEPING_BITS else 0) for m in bar) for bar in p)


def generate(trained: TrainedModel | None, markov: MarkovModel | None,
             opts: GenerationOptions, training_patterns: set[Pattern]) -> GenerationResult:
    notes: list[str] = []
    final_disabled = opts.disabled_bits
    if opts.tom_groove and not final_disabled & TOM_BIT:
        # The pulse is sampled as hats and moved onto the toms afterwards. If the hats were switched off
        # before sampling, the model would hand the pulse to the snare instead.
        opts = replace(opts, disabled_bits=final_disabled & ~TIMEKEEPING_BITS)
    have_baseline = markov is not None and markov.n_bars(None) > 0
    small = bool(opts.artist) and markov is not None and markov.n_bars(opts.artist) < MIN_ARTIST_BARS
    if trained is None and not have_baseline:
        raise NotTrained("Groovee is still learning your library.")
    use_transformer = trained is not None and not small
    if trained is None:
        notes.append("Still learning your library, so this beat uses the quick style model.")
    elif small:
        notes.append(f"Not much data for {opts.artist} yet, so this beat uses a simpler style model.")
    base_seed = opts.seed if opts.seed is not None else random.randrange(2 ** 31)
    rng = random.Random(base_seed)
    forbid = _forbidden(opts)
    pattern = None
    for attempt in range(MAX_TRIES):
        if use_transformer:
            cand = _sample_transformer(trained, opts, torch.Generator().manual_seed(base_seed + attempt))
        else:
            cand = _strip(markov.sample(opts.artist, opts.bars, rng, allow_toms=False,
                                        allow_open_hats=opts.allow_open_hats), opts.disabled_bits)
        pattern = cand
        if _passes(cand, training_patterns, opts.disabled_bits):
            break
    else:
        pattern = _repair(pattern, opts.disabled_bits)
        if pattern in training_patterns:
            pattern = _make_novel(pattern, training_patterns, rng, forbid)
            notes.append("Tweaked slightly so it isn't a copy of a song.")
    if opts.tom_groove:
        pattern = _strip(_apply_tom_groove(pattern, final_disabled), final_disabled)
    if opts.allow_fills or opts.allow_toms:
        pattern = _apply_fill(pattern, opts.allow_toms, opts.disabled_bits)
    return GenerationResult(pattern, "transformer" if use_transformer else "markov", notes)
