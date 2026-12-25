from ..data.tokens import Pattern
from ..drums.vocab import KICK_BIT, SNARE_BIT

W_HIT = 1.0      # a kick under a guitar attack
W_MISS = 0.35    # a kick where the guitar is silent (off the 1 and 3)
W_UNDER = 0.25   # a guitar attack with no kick, snare or crash under it
CRASH_BIT = 1 << 4
BACKBEAT = (4, 12)
DOWNBEATS = (0, 8)


def riff_fit(pattern: Pattern, riff: tuple[float, ...]) -> float:
    """How well a drum pattern locks to a guitar riff (higher is better): kicks that land with the guitar's
    attacks, quiet where it rests. The backbeat snare is neutral and the kick on 1 and 3 is always free."""
    if len(riff) != 16 * len(pattern):
        raise ValueError("The riff and the drum pattern must be the same number of bars.")
    score = 0.0
    for bar_i, bar in enumerate(pattern):
        for step, mask in enumerate(bar):
            hit = riff[bar_i * 16 + step]
            kick = bool(mask & KICK_BIT)
            if step not in BACKBEAT:
                if kick:
                    score += W_HIT * hit
                    if step not in DOWNBEATS:
                        score -= W_MISS * (1.0 - hit)
            if hit > 0 and not mask & (KICK_BIT | SNARE_BIT | CRASH_BIT):
                score -= W_UNDER * hit
    return score
