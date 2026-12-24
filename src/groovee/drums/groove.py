from .vocab import KICK_BIT, SNARE_BIT

HAT_CLOSED_BIT = 1 << 2
_TIMEKEEPING = (1 << 2) | (1 << 3) | (1 << 5)  # closed hat, open hat, ride
MIN_TIMEKEEPING_HITS = 4


def is_driving(bar: tuple[int, ...]) -> bool:
    """A plain rock/punk groove: kick on 1, snare on 2 and 4, hats or ride keeping time."""
    return (
        bool(bar[0] & KICK_BIT)
        and bool(bar[4] & SNARE_BIT)
        and bool(bar[12] & SNARE_BIT)
        and sum(1 for m in bar if m & _TIMEKEEPING) >= MIN_TIMEKEEPING_HITS
        and not any(a & SNARE_BIT and b & SNARE_BIT for a, b in zip(bar, bar[1:]))  # no snare rolls
    )


def add_timekeeping(bar: tuple[int, ...]) -> tuple[int, ...]:
    """Add 8th-note closed hats if the bar lacks timekeeping (never removes hits)."""
    if sum(1 for m in bar if m & _TIMEKEEPING) >= MIN_TIMEKEEPING_HITS:
        return bar
    return tuple(m | HAT_CLOSED_BIT if i % 2 == 0 else m for i, m in enumerate(bar))
