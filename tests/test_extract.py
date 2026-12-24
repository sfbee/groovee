from groovee.drums.extract import extract_bars

K, S, H = 36, 38, 42


def test_extract_quantizes_non_480_tpb(midi_factory):
    p = midi_factory("a.mid", [[(0, K), (4, S), (8, K), (12, S)]], tpb=15360)
    bars = extract_bars(p)
    assert len(bars) == 1
    b = bars[0]
    assert b[0] == 1 and b[8] == 1 and b[4] == 2 and b[12] == 2
    assert sum(1 for m in b if m) == 4


def test_extract_skips_non_44_sections(midi_factory):
    p = midi_factory("b.mid", [[(0, K)], [(0, K)]], ts=(3, 4))
    assert extract_bars(p) == []


def test_extract_corrupt_file_returns_empty(tmp_path):
    p = tmp_path / "bad.mid"
    p.write_bytes(b"not a midi file")
    assert extract_bars(p) == []


def test_extract_no_channel10_returns_empty(tmp_path):
    import mido
    m = mido.MidiFile(ticks_per_beat=480)
    t = mido.MidiTrack(); m.tracks.append(t)
    t.append(mido.Message("note_on", channel=0, note=60, velocity=90, time=0))
    t.append(mido.Message("note_off", channel=0, note=60, velocity=0, time=240))
    p = tmp_path / "melody.mid"; m.save(p)
    assert extract_bars(p) == []


def test_simultaneous_hits_or_into_one_mask(midi_factory):
    p = midi_factory("c.mid", [[(0, K), (0, H), (0, 49)]])
    assert extract_bars(p)[0][0] == (1 | 4 | 16)


def test_file_whose_main_hat_is_note_46_maps_it_to_closed_hat(midi_factory):
    # Songsterr often exports the timekeeping hi-hat as GM 46; treat it as the closed-hat bit.
    p = midi_factory("d.mid", [[(i, 46) for i in range(0, 16, 2)] + [(0, 36), (4, 38)]])
    b = extract_bars(p)[0]
    assert b[2] & 4 and not any(m & 8 for m in b)


def test_open_hat_accents_survive_when_closed_hat_is_main(midi_factory):
    p = midi_factory("e.mid", [[(i, 42) for i in range(0, 16, 2)] + [(15, 46)]])
    b = extract_bars(p)[0]
    assert b[15] & 8 and b[2] & 4
