from .vocab import KICK_BIT, SNARE_BIT

HAT_CLOSED_BIT = 1 << 2
_TIMEKEEPING = (1 << 2) | (1 << 3) | (1 << 5)  # closed hat, open hat, ride
MIN_TIMEKEEPING_HITS = 4


def is_driving(bar: tuple[int, ...], disabled: int = 0) -> bool:
    """A plain rock/punk groove: kick on 1, snare on 2 and 4, hats or ride keeping time.
    Pieces the user switched off (`disabled` bits) are not required."""
    keep = _TIMEKEEPING & ~disabled
    return (
        (bool(disabled & KICK_BIT) or bool(bar[0] & KICK_BIT))
        and (bool(disabled & SNARE_BIT) or (bool(bar[4] & SNARE_BIT) and bool(bar[12] & SNARE_BIT)))
        and (keep == 0 or sum(1 for m in bar if m & keep) >= MIN_TIMEKEEPING_HITS)
        and not any(a & SNARE_BIT and b & SNARE_BIT for a, b in zip(bar, bar[1:]))  # no snare rolls
    )


def add_timekeeping(bar: tuple[int, ...], disabled: int = 0) -> tuple[int, ...]:
    """Add 8th-note hats (or ride, if hats are off) when the bar lacks timekeeping; never removes hits."""
    keep = _TIMEKEEPING & ~disabled
    if keep == 0 or sum(1 for m in bar if m & keep) >= MIN_TIMEKEEPING_HITS:
        return bar
    bit = next(b for b in (HAT_CLOSED_BIT, 1 << 5, 1 << 3) if not disabled & b)
    return tuple(m | bit if i % 2 == 0 else m for i, m in enumerate(bar))
