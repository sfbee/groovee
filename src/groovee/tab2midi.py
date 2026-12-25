"""Convert plain-text drum tabs to MIDI files Groovee can learn from.

    python -m groovee.tab2midi riff.txt                      # writes riff.mid next to it
    python -m groovee.tab2midi *.txt -o "~/my-midi/My Band"  # a whole folder of tabs
    python -m groovee.tab2midi riff.txt -o Riff.mid
"""
import argparse
import sys
from pathlib import Path

from .drums.text_tab import TabError, tab_to_midi


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="groovee.tab2midi", description="Convert text drum tabs to .mid files.")
    ap.add_argument("tabs", nargs="+", type=Path, help="text drum tab file(s)")
    ap.add_argument("-o", "--out", type=Path, help="output folder, or a .mid file name when converting one tab")
    args = ap.parse_args(argv)
    out = args.out.expanduser() if args.out else None
    to_file = out is not None and out.suffix.lower() == ".mid" and len(args.tabs) == 1
    failed = False
    for tab in args.tabs:
        tab = tab.expanduser()
        dest = out if to_file else (out or tab.parent) / (tab.stem + ".mid")
        try:
            tab_to_midi(tab.read_text(encoding="utf-8"), dest)
            print(f"wrote {dest}")
        except (TabError, OSError, UnicodeDecodeError) as e:
            failed = True
            print(f"{tab}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
