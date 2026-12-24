import os
import sys
from pathlib import Path


def app_support_dir() -> Path:
    env = os.environ.get("GROOVEE_HOME")
    p = Path(env) if env else Path.home() / "Library" / "Application Support" / "Groovee"
    p.mkdir(parents=True, exist_ok=True)
    return p


def resource(name: str) -> Path:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "resources" / name
    return Path(__file__).resolve().parents[2] / "resources" / name
