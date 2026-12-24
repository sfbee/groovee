from dataclasses import dataclass

from .drums.vocab import PIECES


@dataclass(frozen=True)
class PieceKit:
    enabled: bool = True
    pitch: int = 0          # semitones, -12..12
    attack_ms: int = 0      # fade-in, 0..50
    decay: float = 1.0      # length multiplier, 0.25..3.0
    level: int = 100        # note velocity 1..127 (also scales Groovee's own loudness)


Kit = dict[str, PieceKit]


def default_kit() -> Kit:
    return {name: PieceKit() for name in PIECES}


def _clamp(v, lo, hi, cast):
    try:
        return cast(min(hi, max(lo, v)))
    except (TypeError, ValueError):
        return cast(lo if lo > 0 else 0) if cast is not float else 1.0


def kit_from_dict(d: dict | None) -> Kit:
    kit = default_kit()
    for name, raw in (d or {}).items():
        if name not in kit or not isinstance(raw, dict):
            continue
        base = kit[name]
        kit[name] = PieceKit(
            bool(raw.get("enabled", base.enabled)),
            _clamp(raw.get("pitch", base.pitch), -12, 12, int),
            _clamp(raw.get("attack_ms", base.attack_ms), 0, 50, int),
            _clamp(raw.get("decay", base.decay), 0.25, 3.0, float),
            _clamp(raw.get("level", base.level), 1, 127, int),
        )
    return kit


def kit_to_dict(kit: Kit) -> dict:
    return {n: {"enabled": p.enabled, "pitch": p.pitch, "attack_ms": p.attack_ms, "decay": p.decay, "level": p.level}
            for n, p in kit.items()}


def disabled_mask(kit: Kit) -> int:
    return sum(1 << bit for bit, name in enumerate(PIECES) if not kit[name].enabled)


def velocities(kit: Kit | None) -> dict[int, int]:
    """Note velocity per piece bit; 100 for everything when there is no kit."""
    kit = kit or default_kit()
    return {bit: kit[name].level for bit, name in enumerate(PIECES)}
