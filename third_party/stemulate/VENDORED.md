# Vendored copy of Stemulate

This folder is an unmodified copy of the Stemulate source (MIT licence, see `LICENSE`), taken from
`Stemulate-v0.1.4-source.zip` (`pyproject.toml` version 0.1.4). Only the repository history (`.git`) and CI
config (`.github`) were left out.

Stemulate turns a song you own (or a set of stems) into separate MIDI files and guitar/bass tab, locally, with
Demucs and Basic Pitch. Groovee uses it to make drum MIDI from recordings:

- Groovee's **🎧 Song → MIDI** window walks a user through it and opens the installed Stemulate app.
- Stemulate's "Groovee folder" setting copies the drum MIDI into a folder Groovee scans.

Stemulate is a separate application with its own Python 3.10 environment and pinned Torch 2.5.1. It is not
imported by Groovee and is not bundled in `Groovee.app`. To install it from this source, see its `README.md`.
Don't edit these files in place. Replace the whole folder when updating to a new Stemulate release.
