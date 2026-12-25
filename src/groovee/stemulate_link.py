"""Glue to the separate Stemulate app (audio -> MIDI), which can copy drum MIDI into a Groovee library folder."""
import subprocess
from pathlib import Path

from .library.names import plain_name

APP_DIRS = (Path("/Applications"), Path("~/Applications").expanduser())


def find_stemulate(chosen: str = "", search=APP_DIRS) -> Path | None:
    """The user's chosen Stemulate.app if it still exists, else the first one in the usual places."""
    if chosen and Path(chosen).expanduser().exists():
        return Path(chosen).expanduser()
    for d in search:
        app = Path(d) / "Stemulate.app"
        if app.exists():
            return app
    return None


def launch(app: Path | str, run=subprocess.run) -> bool:
    try:
        return run(["open", str(app)], check=False).returncode == 0
    except OSError:
        return False


def artist_folder(library_root: Path, artist: str) -> Path:
    """<library>/<artist>, created if needed. Raises ValueError for names that aren't plain folder names."""
    name = plain_name(artist)
    if not name:
        raise ValueError("Please give the artist a plain name (no slashes).")
    folder = Path(library_root) / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder
