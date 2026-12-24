"""Turn a plain-English request into Groovee settings by asking the local `claude` CLI.

Claude only picks settings (style, tempo, bars, fills, kit). The trained model still writes the beat.
"""
import json
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from ..drums.vocab import PIECES

_AUTO = object()
TIMEOUT_S = 60
CANDIDATE_PATHS = ("~/.local/bin/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude")


class DescribeError(Exception):
    """Plain-English failure, safe to show in the status line."""


@dataclass
class Request:
    style: str | None = None
    blend: str | None = None
    bpm: int | None = None
    bars: int | None = None
    allow_fills: bool | None = None
    allow_toms: bool | None = None
    allow_open_hats: bool | None = None
    tom_groove: bool | None = None
    drums_off: list[str] = field(default_factory=list)


def find_claude() -> str | None:
    """Finder-launched apps get a minimal PATH, so also look in the usual install spots."""
    found = shutil.which("claude")
    if found:
        return found
    for p in CANDIDATE_PATHS:
        path = Path(p).expanduser()
        if path.is_file():
            return str(path)
    return None


def _prompt(text: str, styles: list[str]) -> str:
    return (
        "You configure a drum-pattern generator. Reply with ONLY a JSON object, no prose.\n"
        f"Available styles (artists and genres): {json.dumps(styles)}\n"
        f"Drum pieces that can be switched off: {json.dumps(list(PIECES))}\n"
        'Keys (omit any the request does not mention): "style" (one of the styles), "blend" (another style to mix in), '
        '"bpm" (60-260), "bars" (1-4), "fills" (bool), "toms" (bool, tom rolls at the end of the last bar), "tom_groove" (bool, toms play the driving pulse instead of the hats: for tom-heavy beats), "open_hats" (bool), '
        '"drums_off" (list of pieces).\n'
        f"Request: {text}"
    )


def _match(name, styles) -> str | None:
    if not isinstance(name, str):
        return None
    lower = {s.lower(): s for s in styles}
    return lower.get(name.strip().lower())


def _num(v, lo, hi) -> int | None:
    try:
        return min(hi, max(lo, round(float(v))))
    except (TypeError, ValueError):
        return None


def _flag(v) -> bool | None:
    return v if isinstance(v, bool) else None


def parse_reply(text: str, styles: list[str]) -> Request:
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        d = None
    if not isinstance(d, dict):
        raise DescribeError("Claude's answer wasn't something Groovee understood. Try rephrasing.")
    off = d.get("drums_off")
    return Request(
        style=_match(d.get("style"), styles), blend=_match(d.get("blend"), styles),
        bpm=_num(d.get("bpm"), 60, 260), bars=_num(d.get("bars"), 1, 4),
        allow_fills=_flag(d.get("fills")), allow_toms=_flag(d.get("toms")), allow_open_hats=_flag(d.get("open_hats")),
        tom_groove=_flag(d.get("tom_groove")),
        drums_off=[p for p in off if p in PIECES] if isinstance(off, list) else [])


def describe(text: str, styles: list[str], run=subprocess.run, claude_path=_AUTO) -> Request:
    path = find_claude() if claude_path is _AUTO else claude_path
    if not path:
        raise DescribeError("Claude isn't installed on this Mac, so Describe can't be used.")
    cmd = [path, "-p", _prompt(text, styles), "--output-format", "json", "--model", "haiku",
           "--tools", "", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"]
    try:
        with tempfile.TemporaryDirectory() as cwd:  # outside any project, so no CLAUDE.md is picked up
            proc = run(cmd, capture_output=True, text=True, timeout=TIMEOUT_S, cwd=cwd)
    except subprocess.TimeoutExpired:
        raise DescribeError("Claude took too long to answer. Try again.")
    except OSError:
        raise DescribeError("Couldn't start Claude on this Mac.")
    if proc.returncode != 0:
        raise DescribeError("Claude couldn't answer (is it logged in? run `claude` in Terminal once).")
    try:
        body = json.loads(proc.stdout).get("result", "")
    except (json.JSONDecodeError, AttributeError):
        body = proc.stdout
    return parse_reply(body, styles)
