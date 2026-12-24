from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from .data.tokens import Pattern
from .export.midi_out import pattern_to_midi
from .paths import app_support_dir


@dataclass
class Favorite:
    id: str
    label: str
    style: str
    bpm: int
    pattern: Pattern


class Favorites:
    def _file(self) -> Path:
        return app_support_dir() / "favorites.json"

    def list(self) -> list[Favorite]:
        try:
            data = json.loads(self._file().read_text())
            return [Favorite(d["id"], d["label"], d["style"], d["bpm"],
                             tuple(tuple(b) for b in d["pattern"])) for d in data]
        except Exception:
            return []

    def _write(self, items: list[Favorite]) -> None:
        self._file().write_text(json.dumps(
            [{"id": f.id, "label": f.label, "style": f.style, "bpm": f.bpm,
              "pattern": [list(b) for b in f.pattern]} for f in items], indent=1))

    def add(self, pattern: Pattern, bpm: int, label: str, style: str) -> str:
        fid = uuid.uuid4().hex[:8]
        self._write(self.list() + [Favorite(fid, label, style, bpm, pattern)])
        return fid

    def remove(self, fid: str) -> None:
        items = self.list()
        kept = [f for f in items if f.id != fid]
        if len(kept) != len(items):
            self._write(kept)

    def midi_path(self, fid: str, kit=None) -> Path:
        fav = next(f for f in self.list() if f.id == fid)
        safe = re.sub(r"[^\w\- ]", "", fav.label).strip() or "groove"
        d = app_support_dir() / "favorites-midi"
        return pattern_to_midi(fav.pattern, fav.bpm, d / f"{safe}-{fid}.mid", kit=kit)
