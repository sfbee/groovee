PIECES = ("kick", "snare", "hat_closed", "hat_open", "crash", "ride", "tom")
N_PIECES = len(PIECES)
STEPS_PER_BAR = 16

_GM = {
    0: (35, 36),
    1: (37, 38, 40),
    2: (42, 44),
    3: (46,),
    4: (49, 55, 57),
    5: (51, 53, 59),
    6: (41, 43, 45, 47, 48, 50),
}
_NOTE_TO_BIT = {n: bit for bit, notes in _GM.items() for n in notes}

# Canonical note used when writing MIDI / sample playback
BIT_TO_NOTE = {0: 36, 1: 38, 2: 42, 3: 46, 4: 49, 5: 51, 6: 45}

TOM_BIT = 1 << 6
OPEN_HAT_BIT = 1 << 3
KICK_BIT = 1 << 0
SNARE_BIT = 1 << 1


def note_to_bit(note: int) -> int | None:
    return _NOTE_TO_BIT.get(note)
