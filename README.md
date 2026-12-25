# Groovee

A one-click drum-beat generator to be used as a virtual drummer for songwriting ideas. Pick an artist or genre that you've trained the model for, press **Generate**, and hear a new drum pattern in that style, that can be sent to Ableton or other MIDI devices to play the beat for you to riff along to and generate new song ideas. 

Groovee learns from MIDI drum tabs sourced from the directories you configure it to index. 

It utilizes a PyTorch transformer, trained on your machine, to generate the patterns based on your libraries. 

No MIDI tabs are included with the app, and it will need to be trained based on your local libraries you configure it to index.

Built for macOS, and intended for apple silicon only. 

## Features

- **One click:** choose a style (an artist or a genre), press Generate, and the beat plays immediately. You can then edit the pattern in the app, or send it ableton (or other midi clients) as is. 
- **1–4 bars**, with a suggested tempo for each style (the median tempo of that artist's songs), or **Tap** along to a song to set the tempo.
- **Blend** two styles of genres, or artists. 
- **Edit the beat:** click or drag on the pattern grid to add and remove hits, with undo and redo (⌘Z).
- **Tom groove:** the toms carry the pulse instead of the hats.
- **Kit controls:** switch drums on or off and set how hard each is hit.
- **Describe** (optional): type a request in plain English and Claude picks the settings.
- **Listen to my riff:** play guitar into your audio interface and Groovee writes drums in the chosen style that lock to it.
- **Ableton:** a virtual MIDI port, MIDI clock sync, drag-and-drop `.mid`, or an optional clip push via AbletonMCP.
- **Song → MIDI:** a guided hand-off to Stemulate, which transcribes drum MIDI from your own recordings into your library.
- **Tab editor:** a point-and-click editor for drum tabs of up to 64 bars, with live text tab, playback, MIDI and text export, and one-click adding to your library.
- **Several library folders:** add paths to local midi tab libraries to train the model.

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

**Listen to my riff**

1. Plug the guitar into your audio interface. In **Settings → Guitar input**, pick the interface and the input number (the first time, macOS asks to let Groovee use the microphone).
2. Set the **Tempo** and **Bars** (1 to 4), pick a style, and press **🎸 Listen to my riff**.
3. Groovee clicks one bar to count you in, then records your riff for the number of bars you chose. Keep the drums quiet or wear headphones.
4. The notes it heard show in a **guitar** row above the drums. Groovee writes many beats in the chosen style and keeps the one whose kick locks best to your guitar. Edit it like any other beat.

It listens for the rhythm of your playing (where the notes start), not the pitches, so single-note and palm-muted riffs work best.

**Use it with Ableton Live**

- *Live audition:* Groovee opens a MIDI port named **Groovee** at launch. On a MIDI track with a drum instrument (for example Superior Drummer 3), set *MIDI From* to `Groovee` and arm the track. Press **Send to Ableton** and the beat plays through your plugin. Untick **Play sound in Groovee** to hear only Ableton. To make Live follow Groovee's tempo, turn on **Sync** for the Groovee input in Live's MIDI preferences (Groovee sends MIDI clock).
- *Keep a beat:* drag **Drag current beat into Ableton** (or any favorite) onto a MIDI track.
- *Clip push (optional):* enable AbletonMCP in Settings to add the beat as a clip on a new track.

## Making MIDI from songs you own

No MIDI for a song? **🎧 Song → MIDI** (top right) walks you through turning a recording you own into drum MIDI with [Stemulate](third_party/stemulate/), a separate local tool that separates the drums from the mix and transcribes them:

1. Type the artist's name. Groovee makes a folder for them in your library.
2. Set the tempo (tap along to the song if you don't know it).
3. **Open Stemulate**, choose the audio file, tick **Drums**, and paste the artist folder into its **Groovee folder** box. The path is already on your clipboard. Press **Transcribe**.
4. Back in Groovee, press **Done: learn from it**.

Stemulate estimates the drums from the audio (kick, snare and closed hi-hat only), so expect some mistakes. It needs the right tempo and a song that starts on the first beat. Groovee keeps only the bars that sound like a driving groove. Install Stemulate from the source in `third_party/stemulate/` (its README has the steps), or from its own release, and Groovee finds `Stemulate.app` in Applications.

## Writing your own drum tabs

The quickest way is **📝 Tab editor** in the app: click squares to place drum hits, hear them loop, and press **Add to library…** to teach Groovee your own drumming. You can also write the tab as text:

Don't have MIDI for a song? Write the drums as plain text and convert them:

```
title: My Riff
tempo: 180

HH|x-x-x-x-x-x-x-x-|
SD|----o-------o---|
BD|o-------o-------|
```

```bash
.venv/bin/python -m groovee.drumtab riff.txt -o "~/my-midi/My Band"   # writes a .mid Groovee can learn from
.venv/bin/python -m groovee.drumtab song.mid                          # the other way: writes song.txt
```

One character is one 16th note, so each bar is 16 characters. The full format (drum names, accents and ghost notes, repeats, tempo changes) is in [`docs/drum-tab-format.md`](docs/drum-tab-format.md), with working files in [`examples/drum-tabs/`](examples/drum-tabs/). The same tool turns any `.mid` into a text tab so you can see or edit what Groovee learns from. It is a command-line tool and isn't in the packaged app.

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

See `CLAUDE.md` for architecture notes, `docs/drum-tab-format.md` for the text drum-tab format and `docs/superpowers/` for the design and plan.

## Status

Early (0.001). This is a work in progress and should be treated as such. Should be functional enough to be useful for generating drum patterns to riff along to though :)
