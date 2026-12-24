from groovee.drums.vocab import PIECES, note_to_bit


def test_pieces_order():
    assert PIECES == ("kick", "snare", "hat_closed", "hat_open", "crash", "ride", "tom")


def test_note_to_bit_maps_gm():
    assert note_to_bit(36) == 0
    assert note_to_bit(38) == 1
    assert note_to_bit(42) == 2
    assert note_to_bit(46) == 3
    assert note_to_bit(49) == 4
    assert note_to_bit(51) == 5
    assert note_to_bit(45) == 6
    assert note_to_bit(99) is None
