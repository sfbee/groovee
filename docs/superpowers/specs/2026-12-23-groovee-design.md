# Groovee: One-Click Drum Beat Generator — Design

Status: DRAFT for approval. Next step after approval: implementation plan, then BMAD config.

## 1. Intent and why

Stephen's band writes songs by jamming guitars over a drum groove. Groovee is a Mac desktop app that generates a driving 4/4 drum pattern in the style of an artist or genre, learned from Songsterr MIDI tabs the user already owns. A non-technical bandmate clicks one button, hears a new pattern, and keeps the ones they like as song seeds. The goal is fast riff-writing inspiration, not realistic drum performance.

**Success looks like:** a bandmate downloads one file, opens it, picks "Dillinger Four", clicks Generate, and hears a convincing, on-style 4/4 beat within ~2 seconds, with no setup, terminal, Ableton, or Python knowledge.

## 2. Goals / non-goals / anti-goals

**Goals**
- One-click generate + audition, built-in drum sound (no Ableton required).
- Style chosen by artist or genre, learned from the user's local MIDI libraries.
- Multiple library folders configurable in-app; app trains itself from them.
- Generative PyTorch model (conditioned transformer).
- Save/export patterns as .mid; drag-and-drop into Ableton.
- Optional Ableton integration (user-only, later phase).
- Single distributable macOS .app.

**Non-goals (v1)**
- Guitar/bass/melody generation. Full-song arrangement. Time signatures other than 4/4.
- Windows/Linux. App Store distribution / notarization (see Constraints).
- Downloading from Songsterr (user supplies files).
- Cloud services or accounts. Everything runs locally.

**Anti-goals (a failure even if it "works")**
- Output contains fills, rolls, or tom flurries unless the checkbox is on.
- Generated patterns that are verbatim copies of a training bar/loop.
- Anything a bandmate must configure, install Python for, or use a terminal for.
- Audition that is silent or laggy.

## 3. Constraints

- macOS, Apple Silicon only (decided by Stephen; no Intel build). Distributed as an unsigned .app (zip/dmg); first launch requires right-click → Open. Notarization needs a paid Apple Developer account and is a post-v1 decision for Stephen.
- PyTorch bundle makes the app ~400-700 MB. Accepted.
- Training must run on-device (MPS or CPU) in minutes, not hours, for libraries of a few hundred songs.
- Training data is small (hundreds of songs, ~59 per artist at best). Design must resist overfitting.

## 4. Data reality (from sample inspection)

Samples: `~/songsterr-tabs/midi-tabs` (59 Dillinger Four .mid), `~/Music/ableton-mcp/{Minor Threat,Screeching Weasel,Weezer}` (converted `midi/`, plus `raw`/`analysis`/`digests` JSON from an existing pipeline), `~/Music/ableton-mcp-riffing/pop-punk` (55 .mid).

- Drums on MIDI channel 10 (index 9), General MIDI notes: kick 36, snare 38, closed hat 42, open hat 46, crash 49, toms 41/43/45/47/48, ride 51/59.
- Mixed time signatures (4/4 dominant; also 2/4, 3/4, 5/4, 7/8). Train on 4/4 bars only.
- Ticks-per-beat are unusual (15360, 16384, 12288): quantize by ratio, not by assuming 480.
- Filenames contain "(AI)" markers and duplicate versions of the same song: dedupe by normalized title, prefer non-AI versions.
- Artist/genre labels come from folder names (artist = parent folder). Genre mapping is a user-editable table in-app (e.g., artist → "pop-punk", "hardcore").
- `mido` is available; PyTorch is not yet installed.
- Builder should check whether the existing `analysis`/`digests` JSON adds anything the parser doesn't already give; default is to parse MIDI directly and ignore them.

## 5. Approaches considered

**Generator**
1. *Small conditioned transformer* — CHOSEN. Tokenized 16th-grid drum events, artist+genre conditioning, constrained decoding for 4/4 and no-fills. Faithful to "generative AI/PyTorch"; can blend styles. Risk: overfitting/copying with small data → mitigations below.
2. *VAE over 1-2 bar loops* — rejected: less per-artist control, averaged-sounding loops.
3. *Markov/n-gram sampler* — rejected as the product (no PyTorch) but KEPT as a baseline and automatic fallback if a style has too little data.

**App shell**
1. *Python app + PyTorch packaged as .app (py2app/PyInstaller) with a native-feeling GUI* — CHOSEN. One language, one build.
2. *Swift/Tauri shell + Python sidecar* — rejected for v1: nicer UI, much harder build/distribution.

**Ableton**
Virtual MIDI port first (no install inside Ableton), AbletonMCP clip-push later as an advanced, opt-in feature for Stephen's setup.

## 6. Design

### 6.1 Components
1. **Library scanner**: user adds multiple folder paths (persisted); recursive scan for .mid; dedupe; infer artist from parent folder; show counts ("D4: 38 songs usable").
2. **Drum extractor/tokenizer**: channel-10 notes → map to a reduced drum vocabulary (kick, snare, closed hat, open hat, crash, ride, tom-group) → 16th-note grid → 4/4 bars (grouped into 1- and 2-bar patterns). Detects fill bars (e.g., tom density, last-bar-of-phrase deviation, onset-density spike) and tags/removes them from the "core groove" training set; fills available as optional extra content later.
3. **Trainer**: trains the transformer on all libraries with artist and genre tokens (plus a "none" token for dropout so generic generation works). Runs in a background thread with a plain progress bar ("Learning your drummers… 62%"). Retrains automatically when library contents change (hash-based); trained model cached in `~/Library/Application Support/Groovee`.
4. **Generator**: conditions on selected artist/genre (blendable), temperature controlled by a hidden "Surprise me" slider. Constrained decoding enforces exactly 4/4, a 1- or 2-bar pattern, a kick/snare backbone appropriate to driving style, and **no toms/fills unless enabled**. Post-checks reject (a) near-duplicates of any training bar/loop (similarity threshold) and (b) silent/degenerate output; regenerates until it passes.
5. **Player**: built-in drum playback with bundled GM drum samples (or bundled SoundFont via a lightweight synth) looping the pattern at a chosen BPM. Must work with zero setup.
6. **Exporter**: save .mid; drag-and-drop .mid onto Ableton/Finder; "Favorites" list that saves patterns with their settings.
7. **Ableton bridge (optional)**: Phase 1 = virtual MIDI port ("Groovee") streaming the pattern to Ableton for live audition. Phase 2 (Stephen only, opt-in) = AbletonMCP clip push, building on the existing AbletonMCP setup.

### 6.2 UX
Main window, one screen:
```
 Style: [ Dillinger Four ▾ ]   (blend with: [ none ▾ ])
 Tempo: [ 180 ] BPM   Length: (•) 1 bar ( ) 2 bars
 [ ] Allow fills   [ ] Allow tom rolls   [ ] Open hats
          ┌──────────────────────┐
          │      ▶  GENERATE     │   ← big button; plays immediately, loops
          └──────────────────────┘
 [ ♥ Keep ]  [ Save .mid ]  [ Send to Ableton ]
 ── Favorites ───────────────────────────────
 Settings ⚙: library folders, retrain, MIDI port
```
First run: "Add your MIDI folder(s)" → auto-train → ready. Errors are plain English.

### 6.3 Quality / evaluation
- Hold out songs; compare transformer vs Markov baseline on held-out bar likelihood and a simple "is it plausible" ruleset (backbone present, kick on 1, snare on 2/4 for driving styles).
- Automated check that no-fills mode produces zero tom/fill events.
- Near-copy detector with stats reported in training logs.
- Latency target: generate < 2s after training.

## 7. Suggested phasing (input for BMAD epics)
1. **Foundation**: project scaffold, MIDI parsing/tokenization, library scanner, dataset stats.
2. **Model**: baseline sampler, transformer, training loop, evaluation harness, no-fills/4/4 constraints.
3. **Core app**: GUI, generate + audition with built-in sounds, settings, multi-folder libraries, auto-training.
4. **Keep/Export**: favorites, .mid export, drag-and-drop.
5. **Ableton**: virtual MIDI port; later AbletonMCP clip push.
6. **Packaging**: .app build, size/first-launch check on a clean Mac, bandmate-facing README.

## 8. Decided by Stephen
Mac desktop app; non-technical users; one-click audition; 4/4 driving, no fills/rolls unless checkboxes; multiple local library paths; PyTorch generative model; single distributable .app; Ableton via best-fit means (option C: standalone audition + export + optional Ableton). Approved picks: conditioned transformer, Python .app, virtual MIDI first.

## 9. Builder's calls (my defaults, easy to change)
- Reduced 7-piece drum vocabulary and 16th-note grid (no triplet/swing support in v1).
- Training on 4/4 bars only; 1- and 2-bar patterns.
- Unsigned app, right-click → Open.
- GUI toolkit (PySide6/Qt vs. alternatives) and audio engine (bundled samples via a Python audio lib vs. SoundFont synth) are left to the builder; requirement is one-click audition that works offline.
- Ignore existing `analysis`/`digests` JSON unless it proves useful.

## 10. Open questions for Stephen
1. Genre labels: ok to derive from artist folder + an editable artist→genre table? Which genres do you want at launch (pop-punk, hardcore, indie/rock)?
2. ~~Intel support~~ RESOLVED: Apple Silicon only.
3. Should "(AI)" Songsterr transcriptions be included in training or prefer human-made tabs when both exist? (Default: prefer non-AI, fall back to AI.)
