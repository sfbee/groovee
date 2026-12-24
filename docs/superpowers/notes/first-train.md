# First real training run (2026-12-23)

Libraries: ~/songsterr-tabs/midi-tabs + ~/Music/ableton-mcp. 129 songs after dedupe.
Core-groove 1-bar windows per artist: Dillinger Four 3666, Screeching Weasel 946, Weezer 149, Minor Threat 102.
Train/val examples: 7548 / 1769. Device: MPS. Wall time: 8 s (early-stopped at epoch 8, best val loss 0.663 at epoch 4).

Findings:
- Training is fast; the <10 min target is easily met.
- Model overfits after ~4 epochs on this data, so early stopping matters.
- Weezer and Minor Threat have < 200 core bars, so they will use the Markov fallback (plan Task 9) unless more files are added.
