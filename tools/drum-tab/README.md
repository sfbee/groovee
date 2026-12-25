# Drum tab tools

Convert the drum track of a MIDI file to a text tab, and a text tab back to MIDI.

These are separate from `python -m groovee.drumtab`. They keep tempo changes and
time signatures other than 4/4, which `groovee.drumtab` drops. The two text
formats are **not interchangeable**: read each tab with the tool family that
wrote it.

## Setup

Needs Python 3 and [mido](https://pypi.org/project/mido/):

    python3 -m pip install mido

## Usage

    python3 midi2tab.py song.mid > song.txt
    python3 tab2midi.py song.txt song-new.mid [bpm]

Quote file names that contain spaces. `>` overwrites an existing text file, so
use a new name if you have edited the old one. `tab2midi.py` refuses to
overwrite an existing file.

## Tab format

    Tempo 126
    Bar 1
    CC |x---------------|
    HH |--x-x-x-x-x-x-x-|
    SD |----o-------o---|
    BD |o-------o-o-----|

| Row | Drum |
|---|---|
| `CC` | crash |
| `RD` | ride |
| `HH` | hi-hat |
| `T1`, `T2`, `FT` | toms |
| `SD` | snare |
| `BD` | kick |

- Start each row with the two letters, a space and `|`.
- `-` is a rest; any other character is a hit. `O` on the `HH` row is an open hi-hat.
- Each character is a 16th note. The time signature comes from the bar length
  (16 characters is 4/4, 14 is 7/8).
- All rows in a block need the same bar lengths. Separate blocks with a blank line.
- `Tempo N` changes the tempo from the next block. The `[bpm]` argument applies
  only before the first `Tempo` line; the default is 120.
- `Bar N` lines are labels and are ignored.

## Limitations

- Drums only (MIDI channel 10). Guitar and vocal tracks are left out.
- Every hit gets the same velocity.
- Hits are rounded to the nearest 16th note. `midi2tab.py` reports how many moved.
- Similar drums share a row, so variants (such as different crash cymbals) come
  back as a single sound.
- Tempo changes after the last drum hit are dropped.
