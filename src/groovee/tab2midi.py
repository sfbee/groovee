"""Kept for older instructions: `python -m groovee.tab2midi` is now `python -m groovee.drumtab`."""
import sys

from .drumtab import main

if __name__ == "__main__":
    sys.exit(main())
