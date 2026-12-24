import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

_GENERIC_DIRS = {"midi", "mid", "raw", "tabs", "export", "exports", "midi-tabs"}
_AI_RE = re.compile(r"\(\s*ai\s*\)", re.I)


@dataclass(frozen=True)
class Song:
    path: Path
    artist: str
    title: str
    is_ai: bool


@dataclass
class ScanResult:
    songs: list[Song] = field(default_factory=list)
    skipped: list[tuple[Path, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def normalize_title(name: str) -> str:
    stem = re.sub(r"\.(mid|midi)$", "", name, flags=re.I)
    stem = _AI_RE.sub("", stem)
    stem = unicodedata.normalize("NFKC", stem).lower()
    stem = re.sub(r"[^\w\s]", "", stem)
    return re.sub(r"\s+", " ", stem).strip()


def _artist_for(path: Path, root: Path) -> str:
    rel = path.relative_to(root)
    if len(rel.parts) > 1 and rel.parts[0].lower() not in _GENERIC_DIRS:
        return rel.parts[0]
    return root.name


def scan(folders: list[Path]) -> ScanResult:
    result = ScanResult()
    best: dict[tuple[str, str], Song] = {}
    for root in folders:
        root = Path(root)
        if not root.is_dir():
            result.warnings.append(f"Folder not found: {root}")
            continue
        try:
            files = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in (".mid", ".midi"))
        except OSError as e:
            result.warnings.append(f"Could not read {root}: {e}")
            continue
        for p in files:
            artist = _artist_for(p, root)
            song = Song(p, artist, normalize_title(p.name), bool(_AI_RE.search(p.name)))
            key = (artist, song.title)
            cur = best.get(key)
            if cur is None or (cur.is_ai and not song.is_ai):
                if cur is not None:
                    result.skipped.append((cur.path, "duplicate (AI version replaced)"))
                best[key] = song
            else:
                result.skipped.append((p, "duplicate"))
    result.songs = sorted(best.values(), key=lambda s: (s.artist, s.title))
    return result
