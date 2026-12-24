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


def split_core_and_fills(bars: list[tuple[int, ...]]) -> tuple[list, list]:
    """Core groove bars (no toms, no fill-like bars) vs. everything else."""
    if not bars:
        return [], []
    med = median(density(b) for b in bars)
    core, fills = [], []
    for b in bars:
        if is_fill(b, med) or any(m & TOM_BIT for m in b):
            fills.append(b)
        else:
            core.append(b)
    return core, fills
