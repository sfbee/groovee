# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Groovee: a macOS (Apple Silicon only) desktop app. A user picks an artist or genre, clicks one button, and hears a new 4/4 driving drum pattern learned from Songsterr MIDI files in their local libraries. Used by non-technical bandmates, so the UX must stay one-click with plain-English messages. Design and plan live in `docs/superpowers/specs/` and `docs/superpowers/plans/`; measurement notes (training, evaluation, AbletonMCP protocol) in `docs/superpowers/notes/`. `README.md` is the user-facing overview.

## Commands

```bash
.venv/bin/pytest -q                         # whole suite (~50 s; UI tests run Qt offscreen)
.venv/bin/pytest tests/test_generate.py -q  # one file
.venv/bin/pytest tests/test_ui.py -q -k kit # one test by name
.venv/bin/python -m groovee.app.main        # run the app from source
.venv/bin/python -m groovee.model.evaluate ~/songsterr-tabs/midi-tabs ~/Music/ableton-mcp   # train + compare transformer vs Markov baseline
./packaging/build.sh                        # PyInstaller -> dist/Groovee.app and dist/Groovee.zip (~600 MB / ~190 MB)
```

- Python 3.12 venv at `.venv` (`uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -e ".[dev]"`). `pyproject.toml` sets `pythonpath = ["src"]`, so tests import `groovee` without installing.
- `build.sh` fails at `rm -rf dist` if the packaged app is still running; quit it first.
- Tests set `GROOVEE_HOME` to a temp dir; app data (settings, trained model, favorites) otherwise lives in `~/Library/Application Support/Groovee`. Use `GROOVEE_HOME` for any manual run that must not touch real state.
- `tests/conftest.py:make_midi` / the `midi_factory` fixture builds synthetic channel-10 MIDI files (supports `tpb`, `ts`, `bpm`). Real-data smoke checks use `~/songsterr-tabs/midi-tabs` and `~/Music/ableton-mcp`.

## Architecture

The pipeline is **library -> bars -> tokens -> model -> constrained generation -> playback/export**, with a Qt-free core and a thin GUI.

- **`Pattern`** (`data/tokens.py`) is the shared type: `tuple[bar][step]` of 7-bit masks, 16 steps per bar, 1-4 bars. Bit order is fixed by `drums/vocab.py:PIECES` (kick, snare, hat_closed, hat_open, crash, ride, tom). Everything (extractor, model, player, MIDI export, Ableton bridges) speaks this type.
- **Data**: `library/scanner.py` (multi-folder scan, dedupe preferring non-"(AI)" tabs; artist = first folder under the configured root) -> `drums/extract.py` (channel-10 notes to 4/4 bars on a 16th grid, quantized by ticks-per-beat ratio; normalizes Songsterr's habit of exporting the main hi-hat as GM 46) -> `data/dataset.py` (windows of 1-4 bars from runs of *driving* bars; train/val split is by song).
- **"Driving bar" is defined once** in `drums/groove.py:is_driving` (kick on 1, snare on 2 and 4, >=4 hat/ride hits, no snare rolls, with `disabled` kit bits relaxing requirements). Training data filtering, generation acceptance, and repair all use it. Changing it changes what the model learns, so retrain and re-evaluate.
- **Model**: `model/transformer.py` is a small causal transformer over `[BOS, genre, artist, 16-64 step tokens, EOS]` (a step token = mask + 3). `MAX_LEN` in `model/train.py` must cover 4 bars; `train.load()` rejects models saved with a shorter context. `model/markov.py` is the baseline and the fallback for artists with < `MIN_ARTIST_BARS` bars.
- **Generation** (`model/generate.py`): logit-masked sampling (never emits toms; honors open-hat and disabled-kit bits), rejection loop, then repair and a minimal "make novel" tweak. Copy protection only covers *distinctive* patterns (< 3 songs, `engine.IDIOM_MIN_SONGS`); common grooves are the style and must pass through unchanged. Fills/tom rolls are added after sampling by `_apply_fill`, never sampled. `tom_groove` (option) is likewise a post-step, `_apply_tom_groove`: hat/ride hits move onto the tom, kick/snare/crash stay (the model has no tom-driven training bars, so it can't be sampled).
- **`engine.py`** (`Engine`) is the Qt-free orchestrator: scan, fingerprint-based retrain/cache (`train.library_fingerprint`), Markov baseline available immediately while the transformer trains, `make_options` (maps a style name to artist or genre, applies settings and kit), `suggested_bpm` (median of the songs' own MIDI tempos), recent-beat repeat avoidance.
- **GUI** (`app/main_window.py`, `app/workers.py`; `DescribeWorker` runs the CLI off the UI thread): `MainWindow` takes injectable `player`, `midi_sender`, `mcp_push`, `mcp_tempo`, so tests pass fakes (`FakePlayer`, `FakeSender` in `tests/test_ui.py`). Training runs in a `QThread`; generation is synchronous. A folder change during training sets a pending-retrain flag.
- **Kit** (`kit.py`, persisted in `settings.kit`): per-drum on/off (stripped at generation via `disabled_bits`), `level` (note velocity; applied by MIDI export, the live MIDI port, the MCP clip push and Groovee's own loudness), and pitch/attack/length (Groovee's built-in sound only).
- **Describe** (`ai/describe.py`): optional text box that shells out to the local `claude -p` CLI (Haiku, no tools, run from a temp cwd) to turn plain English into settings (style, blend, bpm, bars, fills, toms, tom groove, open hats, drums off; `_describe_done` applies them to the normal widgets, then generates). Claude only picks settings; the trained model still writes the beat. Hidden when `claude` isn't found (`find_claude` also checks ~/.local/bin etc., since Finder-launched apps have a minimal PATH). Requires the user to have Claude Code installed and logged in.
- **Pattern grid** (`app/pattern_grid.py`): replaces the old text view; clicking a cell toggles that hit and dragging (any direction, across rows too) paints on/off (one `changed` on release; each drag is one undo step, `undo`/`redo` re-emit `changed`, `set_pattern` resets history; ⌘Z is routed in `MainWindow._undo_key`); `MainWindow._pattern_edited` updates `current`, replays and resends it, so Keep/Save/Send/drag all use the edited beat.
- **Text drum tabs** (`drums/text_tab.py`, CLI `drumtab.py`; `tab2midi.py` is a thin alias): `tab_to_midi` parses a plain-text format (one char per 16th, `BD|o---|` lines, blank line = new section, `tempo:`/`repeat:`/`title:` directives) into channel-10 GM MIDI, using the same note numbers Groovee's extractor reads back; `midi_to_tab` goes the other way through `extract_bars` (so it is lossy: 16th grid, no velocities, one tom; round trips are exact at the bar-mask level, and `drumtab` picks the direction by file extension). Format spec in `docs/drum-tab-format.md`; the examples in `examples/drum-tabs/` are tested. `bars_to_tab` / `parse_tab_bars` are the bars-level versions the editor uses.
- **Tab editor** (`app/tab_editor.py`): separate window opened from `MainWindow.open_tab_editor` (one at a time; closes with the main window). Holds a list of up to 64 bars, shown as one `PatternGrid` per four bars (rebuilt on structure changes), with its own whole-tab undo stack (each grid's own history is unused), a live read-only text view from `bars_to_tab`, preview through the main window's `player`, open/save text and MIDI, and `save_to_library` (writes `<root>/<artist>/<name>.mid` then calls back `MainWindow.start_training`). File dialogs are overridable methods (`ask_open`, `ask_save`, `ask_library_target`) so tests don't open real dialogs.
- **Tap tempo** (`tap_tempo.py`, Qt-free, injectable clock): average of the last 6 gaps between taps, restarts after a 2 s pause, clamped to 60-260. `MainWindow._tap_clicked` and `TabEditor._tap_clicked` set their BPM spin from it.
- **Stemulate** (`third_party/stemulate/`, unmodified MIT source of a separate audio -> MIDI app with its own Python 3.10 env; not imported or bundled): `stemulate_link.py` finds `Stemulate.app` (`settings.stemulate_app` or /Applications, ~/Applications) and launches it; `app/stemulate_dialog.py` (`MainWindow.open_stemulate`) creates `<library>/<artist>/` so Stemulate's "Groovee folder" option copies `<project>-drums.mid` into it, then `start_training`. `library/names.py:plain_name` is the shared safe-name check. `pytest` only collects `tests/` (`testpaths`), so the vendored tests don't run here.
- **Look** (`app/theme.py`, applied app-wide in `app/main.py`): Fusion style + dark palette + one stylesheet; colour buttons with `theme.accent(button, "teal"|"pink"|"violet"|"amber"|"ghost")`. `app/drum_spinner.py` is the busy indicator (two drumsticks circling eight pads, pads glow as they are hit; its timer only runs while visible). `MainWindow._busy_on/_busy_off(reason, ...)` drive the busy row (training with a progress bar, Describe without); keep using them so several jobs can overlap.
- **Sound**: `audio/synth.py` generates drum one-shots on demand (pitch/attack/decay come from `kit.py` / settings); `audio/player.py` renders one loop and plays it with sounddevice, swapping patterns at loop boundaries.
- **Ableton**: `ableton/midi_port.py` opens a virtual MIDI port "Groovee" at launch and streams notes plus MIDI clock/start/stop (tempo changes apply per 16th step). `ableton/mcp_push.py` talks JSON over TCP localhost:9877 to the existing AbletonMCP remote script (opt-in via settings): creates a track/clip, and sets tempo. Protocol notes are in `docs/superpowers/notes/ableton-mcp.md`. Neither bridge has been verified against a live Ableton session.

## Conventions worth knowing

- TDD was used throughout: tests come first and exist for every module; UI behavior is tested via `pytest-qt` with fakes, not real audio/MIDI.
- Settings (`settings.py`) load defensively: corrupt JSON is backed up and replaced by defaults; values like `bars` and the kit are clamped on load (`kit.py:kit_from_dict`).
- The app is distributed unsigned; first launch on newer macOS needs System Settings -> Privacy & Security -> Open Anyway.
