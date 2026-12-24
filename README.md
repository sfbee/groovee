# Groovee

A one-click drum-beat generator for songwriting. Pick an artist or genre, press **Generate**, and hear a new 4/4 driving drum pattern in that style, then play guitar over it.

Groovee learns from MIDI drum tabs in your own folders (for example Songsterr exports). A small PyTorch transformer, trained on your machine, writes the patterns. Nothing is uploaded, and no MIDI files are included with the app.

macOS, Apple Silicon only. Built for bandmates who don't want to touch a terminal.

## Features

- **One click:** choose a style (an artist or a genre), press Generate, and the beat plays immediately.
- **Driving by default:** straight 4/4 with kick on 1, snare on 2 and 4, and steady hats. No fills or rolls unless you tick **Allow fills** or **Allow tom rolls**.
- **1–4 bars**, with a suggested tempo for each style (the median tempo of that artist's songs).
- **Blend** two styles, for example Dillinger Four with Weezer.
- **Edit the beat:** click or drag on the pattern grid to add and remove hits, with undo and redo (⌘Z).
- **Tom groove:** the toms carry the pulse instead of the hats.
- **Kit controls:** switch drums on or off and set how hard each is hit.
- **Describe** (optional): type a request in plain English and Claude picks the settings.
- **Ableton:** a virtual MIDI port, MIDI clock sync, drag-and-drop `.mid`, or an optional clip push via AbletonMCP.
- **Several library folders:** add as many as you like.

## Install

**The app:** download `Groovee.zip` from [Releases](../../releases), unzip it, and drag `Groovee.app` to Applications. It's unsigned, so the first time open **System Settings → Privacy & Security → Open Anyway**.

**From source** (Python 3.12):

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
.venv/bin/python -m groovee.app.main
```

## Your MIDI library

Groovee reads drum parts (MIDI channel 10) from `.mid` files. The **first folder under each library folder is the artist**:

```
my-midi/
├── Dillinger Four/
│   ├── Song One.mid
│   └── Song Two.mid
├── Minor Threat/
│   └── Straight Edge.mid
└── Weezer/
    └── ...
```

Add `my-midi` in **⚙ Settings → Add folder**. Groovee trains on first launch (under a minute for a few hundred songs) and again whenever the files change. Genres come from an editable artist-to-genre table in Settings. An artist needs roughly 200 clean bars, about 10–15 songs, for a good result. With less, Groovee uses a simpler style model.

## Usage

**Generate a beat**

1. Pick **Style**, for example `Dillinger Four` or `hardcore`.
2. Pick the number of **Bars**. Leave **Match style tempo** ticked to use the artist's usual BPM.
3. Press **GENERATE**. Press it again for a different beat.
4. **♥ Keep** to save it to Favorites. **Save .mid…** exports a file.

**Describe it** (needs [Claude Code](https://claude.com/claude-code) installed and logged in; the box is hidden otherwise)

```
fast and raw like early D4, mostly closed hats with some open, no ride
driving tribal beat with only kick, tom, and snare
2 bars of Minor Threat, with fills
slow Weezer, 100 BPM, no crash
```

Claude only chooses the settings (style, tempo, bars, fills, kit). The trained model still writes the beat.

**Use it with Ableton Live**

- *Live audition:* Groovee opens a MIDI port named **Groovee** at launch. On a MIDI track with a drum instrument (for example Superior Drummer 3), set *MIDI From* to `Groovee` and arm the track. Press **Send to Ableton** and the beat plays through your plugin. Untick **Play sound in Groovee** to hear only Ableton. To make Live follow Groovee's tempo, turn on **Sync** for the Groovee input in Live's MIDI preferences (Groovee sends MIDI clock).
- *Keep a beat:* drag **Drag current beat into Ableton** (or any favorite) onto a MIDI track.
- *Clip push (optional):* enable AbletonMCP in Settings to add the beat as a clip on a new track.

## How it works

```
MIDI library → 4/4 bars on a 16th grid → tokens → conditioned transformer
            → constrained sampling → playback / .mid / Ableton
```

Groovee trains on "driving" bars, which have a kick on 1, snare on 2 and 4, and steady hats. It samples with those rules enforced, so output stays in the pocket. It avoids copying distinctive riffs from a single song and doesn't repeat recent beats. A second-order Markov model is the fallback while the transformer trains.

## Development

```bash
.venv/bin/pytest -q                      # full suite (about 1 minute, Qt runs offscreen)
.venv/bin/python -m groovee.model.evaluate ~/my-midi   # train and compare transformer vs Markov
./packaging/build.sh                     # dist/Groovee.app and dist/Groovee.zip (quit Groovee first)
```

See `CLAUDE.md` for architecture notes, `docs/superpowers/` for the design and plan, and `README-bandmates.md` for a plain-English guide for non-technical users.

## Status

Early (0.001). Not yet verified on a second Mac, or with a live Ableton and Superior Drummer 3 session. Kit pitch, attack and length change Groovee's built-in sound only. For plugins like SD3, only per-drum level (velocity) carries over.
