"""Convert drum tabs both ways: text tab -> MIDI and MIDI -> text tab, chosen by file extension.

    python -m groovee.drumtab riff.txt                       # writes riff.mid beside it
    python -m groovee.drumtab song.mid                       # writes song.txt beside it
    python -m groovee.drumtab *.txt -o "~/my-midi/My Band"   # a folder of tabs into a library folder
    python -m groovee.drumtab song.mid -o song-tab.txt       # a single file, named
"""
import argparse
import sys
from pathlib import Path

from .drums.text_tab import TabError, midi_to_tab, tab_to_midi

TEXT_TYPES = {".txt", ".tab"}
MIDI_TYPES = {".mid", ".midi"}


def convert(src: Path, dest: Path) -> Path:
    kind = src.suffix.lower()
    if kind in TEXT_TYPES:
        return tab_to_midi(src.read_text(encoding="utf-8"), dest)
    if kind in MIDI_TYPES:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(midi_to_tab(src), encoding="utf-8")
        return dest
    raise TabError("not a .txt/.tab drum tab or a .mid/.midi file")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="groovee.drumtab", description="Convert drum tabs between text and MIDI.")
    ap.add_argument("files", nargs="+", type=Path, help=".txt/.tab text tabs (-> .mid) or .mid/.midi files (-> .txt)")
    ap.add_argument("-o", "--out", type=Path,
                    help="output folder, or a file name (.mid or .txt) when converting a single file")
    args = ap.parse_args(argv)
    out = args.out.expanduser() if args.out else None
    to_file = out is not None and out.suffix.lower() in TEXT_TYPES | MIDI_TYPES and len(args.files) == 1
    failed = False
    for src in args.files:
        src = src.expanduser()
        ext = ".mid" if src.suffix.lower() in TEXT_TYPES else ".txt"
        dest = out if to_file else (out or src.parent) / (src.stem + ext)
        try:
            print(f"wrote {convert(src, dest)}")
        except (TabError, OSError, UnicodeDecodeError) as e:
            failed = True
            print(f"{src}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
