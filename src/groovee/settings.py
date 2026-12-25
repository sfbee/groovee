import json
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path

from .paths import app_support_dir

DEFAULT_GENRES = {
    "Dillinger Four": "pop-punk",
    "Screeching Weasel": "pop-punk",
    "Minor Threat": "hardcore",
    "Weezer": "indie-rock",
}


@dataclass
class Settings:
    library_paths: list[Path] = field(default_factory=list)
    artist_genres: dict[str, str] = field(default_factory=dict)
    bpm: int = 180
    bars: int = 1
    allow_fills: bool = False
    allow_toms: bool = False
    allow_open_hats: bool = True
    tom_groove: bool = False
    enable_ableton_mcp: bool = False
    play_sound: bool = True
    auto_tempo: bool = True
    kit: dict = field(default_factory=dict)
    input_device: str = ""   # audio interface the guitar is plugged into ("" = the Mac's default input)
    input_channel: int = 0   # which input on it, counting from 0
    stemulate_app: str = ""  # where the user keeps Stemulate.app, if not in a standard place


def _file() -> Path:
    return app_support_dir() / "settings.json"


def save(s: Settings) -> None:
    d = asdict(s)
    d["library_paths"] = [str(p) for p in s.library_paths]
    _file().write_text(json.dumps(d, indent=2))


def load() -> Settings:
    f = _file()
    if not f.exists():
        return Settings()
    try:
        d = json.loads(f.read_text())
        d["library_paths"] = [Path(p) for p in d.get("library_paths", [])]
        known = Settings.__dataclass_fields__
        st = Settings(**{k: v for k, v in d.items() if k in known})
        st.bars = min(4, max(1, int(st.bars)))
        st.input_channel = min(31, max(0, int(st.input_channel)))
        return st
    except Exception:
        f.rename(f.with_name(f"settings.json.bak{int(time.time())}"))
        return Settings()


def genre_for(s: Settings, artist: str) -> str:
    return s.artist_genres.get(artist) or DEFAULT_GENRES.get(artist, "unknown")
