from statistics import median

from .vocab import SNARE_BIT, TOM_BIT

_BACKBONE_SNARE_STEPS = (4, 12)


def density(bar: tuple[int, ...]) -> int:
    """Total number of hits in a bar."""
    return sum(bin(m).count("1") for m in bar)


def is_fill(bar: tuple[int, ...], context_median_density: float) -> bool:
    toms = sum(1 for m in bar if m & TOM_BIT)
    if toms >= 2:
        return True
    off_snares = sum(1 for i, m in enumerate(bar) if (m & SNARE_BIT) and i not in _BACKBONE_SNARE_STEPS)
    return density(bar) > 1.5 * context_median_density and (off_snares + toms) >= 3


def core_flags(bars: list[tuple[int, ...]]) -> list[bool]:
    """True for each bar that is a plain groove (no toms, not fill-like, not silent)."""
    if not bars:
        return []
    med = median(density(b) for b in bars)
    return [
        density(b) > 0 and not is_fill(b, med) and not any(m & TOM_BIT for m in b)
        for b in bars
    ]


def split_core_and_fills(bars: list[tuple[int, ...]]) -> tuple[list, list]:
    """Core groove bars vs. everything else."""
    flags = core_flags(bars)
    return [b for b, f in zip(bars, flags) if f], [b for b, f in zip(bars, flags) if not f]
