# Writing drum tabs in plain text

You can write a drum part in a text file and turn it into a MIDI file that Groovee learns from. Use it for your own songs, or for parts you work out by ear. No notation software is needed.

## A first example

Save this as `riff.txt`:

```
title: My Riff
tempo: 180

HH|x-x-x-x-x-x-x-x-|
SD|----o-------o---|
BD|o-------o-------|
```

Convert it:

```bash
.venv/bin/python -m groovee.drumtab riff.txt
```

That writes `riff.mid` next to the text file.

## How to read a drum line

```
SD|----o-------o---|
│  │                │
│  │                └─ bar line
│  └─ one character per 16th note (16 per bar)
└─ which drum
```

A bar in 4/4 has four beats. With 16 characters, each beat is four characters, and each character is a 16th note:

```
beat:  1       2       3       4
step:  0 1 2 3 4 5 6 7 8 9 ...
       o - - - o - - - o - - - o - - -
       ^ the "1"   ^ the "2"
```

So `----o-------o---` puts the snare on beat 2 (step 4) and beat 4 (step 12). Every drum line in a block needs the same number of bars. Each bar needs to be the same length on every line, so keep the bar lines lined up.

## Drums

| Write | Drum | MIDI note |
|---|---|---|
| `BD`, `K`, `KICK` | Kick | 36 |
| `SD`, `S`, `SNARE` | Snare | 38 |
| `HH`, `CH`, `HAT` | Hi-hat | 42 closed (`x`) or 46 open (`o`) |
| `OH` | Open hi-hat, always open | 46 |
| `CC`, `CR`, `C`, `CRASH` | Crash | 49 |
| `RD`, `R`, `RIDE` | Ride | 51 |
| `T`, `TOM`, `LT` | Tom (low) | 45 |
| `HT`, `MT`, `FT` | High, mid and floor tom | 50, 47, 43 |

Names are not case-sensitive, and you can put the drums in any order. On a hi-hat line, `x` is a closed hit and `o` is an open one. Groovee treats every tom as one "tom" drum, so the different tom pitches are kept in the MIDI file but not told apart when it learns.

## Hits

| Character | Meaning | Velocity |
|---|---|---|
| `x` or `o` | normal hit | 100 |
| `X` or `O` | accent | 120 |
| `g` | ghost note | 50 |
| `-` or `.` | rest | none |

Only those characters can appear inside a bar. Anything else (such as a stray space) gets an error with the line number.

## Bar length

| Characters in a bar | Each character is a |
|---|---|
| 16 | 16th note (the usual choice) |
| 8 | 8th note |
| 4 | quarter note |
| 32 | 32nd note |

```
HH|xxxxxxxx|        # 8th-note hats
BD|o---o---|        # kick on 1 and 3
```

Groovee itself works on a 16th-note grid, so write in 16ths when you can. Triplets aren't supported. Only 4/4 is supported.

## Several bars

Put bars on one line, separated by `|`:

```
HH|x-x-x-x-x-x-x-x-|x-x-x-x-x-x-x-x-|
SD|----o-------o---|----o-------o---|
BD|o-------o-------|o-----o-o-------|
```

To start a new section, leave a **blank line**. Each section is played after the previous one:

```
HH|x-x-x-x-x-x-x-x-|
SD|----o-------o---|
BD|o-------o-------|

HH|x-x-x-x-x-x-x-x-|
SD|----o-------o---|
BD|o---o---o-o-----|
```

## Extra lines

These are optional and go anywhere in a section:

| Line | What it does |
|---|---|
| `title: Name` | Stores a title in the MIDI file |
| `tempo: 180` | Sets the tempo (60–260 BPM) from this section on. The default is 120. Use it again in a later section for a tempo change. |
| `repeat: 4` | Plays this section 4 times (1–64) |
| `time: 4/4` | Optional. Any other time signature is an error. |
| `# text` | A comment. It can go on its own line or at the end of a line. |

```
# verse
tempo: 170
repeat: 4
HH|x-x-x-x-x-x-x-x-|
SD|----o-------o---|
BD|o-----o-o-------|
```

## Editing with the mouse

In Groovee, press **📝 Tab editor** (top right) to open a point-and-click editor. It starts from the beat you're listening to, or from four blank bars.

- Click a square to add or remove a hit. Click and drag to paint a run of hits across a row or down several drums.
- **+ 4 bars**, **+ 1 bar** and **− Last bar** change the length (1 to 64 bars). **Undo** and **Redo** (⌘Z, ⇧⌘Z) cover every change.
- **▶ Play** loops the whole tab through Groovee's built-in sound at the tempo you set. Edits restart it.
- The **text tab** underneath updates as you edit, and **Copy text** puts it on the clipboard.
- **Open…** reads a `.txt` or `.tab` drum tab, or a `.mid` file. **Save text…** and **Save MIDI…** write the tab out.
- **Add to library…** saves the tab as a MIDI file in `<your library folder>/<artist>/<song>.mid` and Groovee relearns straight away. This is the quickest way to add your own band's drum parts.

Like the MIDI to text conversion below, the editor keeps what Groovee learns from: the hits on a 16th-note grid, one tom, and a single tempo. Accents, ghost notes and tempo changes are not kept when a file is opened in it.

## Converting

One tool converts both ways. It picks the direction from the file extension: `.txt` or `.tab` becomes `.mid`, and `.mid` or `.midi` becomes `.txt`. Run it from the project folder (see the README for setup):

```bash
# text tab -> MIDI, writes riff.mid beside it
.venv/bin/python -m groovee.drumtab riff.txt

# MIDI -> text tab, writes song.txt beside it
.venv/bin/python -m groovee.drumtab song.mid

# choose the output name (one file at a time)
.venv/bin/python -m groovee.drumtab riff.txt -o "Riff.mid"

# a whole folder of tabs into an artist folder in your library
.venv/bin/python -m groovee.drumtab tabs/*.txt -o "~/my-midi/My Band"
```

If a file has a mistake, the converter says which file, which line and what's wrong, and carries on with the other files. For example: `riff.txt: line 3: unknown drum 'XX'. Use BD, SD, HH, OH, CC, RD, T (or HT, MT, LT, FT)`.

### MIDI to text

This is handy for checking what Groovee will learn from a file, or for editing a drum part by hand. The text shows the file the way Groovee reads it:

- Only channel-10 drum notes in 4/4 bars are shown. Other bars are skipped.
- Notes snap to the 16th-note grid, and velocities are dropped, so there are no accents or ghost notes.
- Every tom becomes `T`. A file whose main hi-hat is note 46 (some Songsterr exports do this) reads as a normal closed hi-hat.
- Drums that never play in the file are left out. Cymbals are listed first and the kick last, like a printed tab.
- Bars are grouped four to a section. A run of identical sections becomes `repeat: N`, so a long song with one groove stays short.
- The tempo is the one the file spends most of its time at. Tempo changes aren't kept.

Converting a text tab to MIDI and back gives the same bars Groovee sees, and so does converting a MIDI file to text and back.

Working examples are in `examples/drum-tabs/`.

## Using the files in Groovee

1. Put the `.mid` files in a folder named for the artist or band inside your library folder: `my-midi/My Band/riff.mid`. The folder name is the artist name in Groovee.
2. Add `my-midi` in **⚙ Settings → Add folder** if it isn't there already. Groovee retrains on the next launch.

**How much you need:** Groovee learns an artist's style from roughly 200 bars of 4/4 drumming, which is about 10 to 15 songs. With less, it falls back to a simpler model and says so. Bars it doesn't count as "driving" are ignored for training: the kick on 1, snare on 2 and 4 and at least four hi-hat or ride hits are needed. Tom-only and fill bars are skipped, so write the main groove of each section and keep fills out of the lines you want Groovee to learn. Your tabs will also count toward the style of any genre you assign your band to in Settings.

You can also open a converted `.mid` in Ableton or any other MIDI program to hear it.

## Common mistakes

| Message | Fix |
|---|---|
| `each bar must be 4, 8, 16 or 32 characters long` | Count the characters between the `\|` marks. |
| `every drum line in a block needs the same number of bars` | Every line in a section must have the same number of bars. |
| `unknown drum 'XX'` | Check the label before the first `\|`. |
| `'?' isn't a drum hit` | Use `x o X O g - .` inside bars. |
| `Groovee only reads 4/4 drum tabs` | Remove or fix the `time:` line. |
