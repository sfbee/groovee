# Evaluation (2026-12-23, D4 + Minor Threat + Screeching Weasel + Weezer, 129 songs)

| metric | transformer | Markov baseline |
|---|---|---|
| held-out per-token loss (nats) | 0.663 | 1.440 |
| raw samples passing backbone rules (kick on 1, snare on 2 & 4) | 57% | n/a |
| raw samples that are exact copies of a training bar | 72% | n/a |

Caveats: loss figures are close but not identical measures (transformer loss includes one end-of-pattern token per example). Raw = before the repair/novelty step in generate().

Read: the transformer clearly beats the baseline, so the gate passes. Punk grooves are extremely repetitive, so most raw samples are exact copies of a common training bar; generate() forces novelty by tweaking off-backbone ghost notes. That works, but output variety is mostly "common groove + small variation". A future improvement is a higher default temperature or a diversity penalty.

## After real-data tuning (same day)
Songsterr's main hi-hat is often exported as GM 46, and only ~25% of D4 bars are plain driving grooves (rest: half-time, crash-only, sparse). Changes: per-file hat normalization, and training/generation now use a single "driving bar" definition (kick on 1, snare on 2 & 4, >=4 hat/ride hits, no snare rolls).
transformer val loss 0.557 | markov val loss 0.820 | raw rule pass 100% | raw near-copies 89%
