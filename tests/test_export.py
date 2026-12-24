from groovee.drums.extract import extract_bars
from groovee.export.midi_out import pattern_to_midi
import mido

K, S, H = 1, 2, 4
P = (tuple([K | H, 0, H, 0, S | H, 0, H, 0, K | H, 0, H, K, S | H, 0, H, 8]),)


def test_exported_midi_roundtrips_via_extract_bars(tmp_path):
    f = tmp_path / "p.mid"
    pattern_to_midi(P, 180, f)
    assert tuple(extract_bars(f)) == P


def test_two_bars_roundtrip(tmp_path):
    f = tmp_path / "p2.mid"
    pattern_to_midi(P + P, 150, f)
    assert tuple(extract_bars(f)) == P + P


def test_tempo_meta_written(tmp_path):
    f = tmp_path / "t.mid"
    pattern_to_midi(P, 180, f)
    tempos = [m.tempo for t in mido.MidiFile(f).tracks for m in t if m.type == "set_tempo"]
    assert tempos == [mido.bpm2tempo(180)]


def test_uses_channel_10_and_gm_notes(tmp_path):
    f = tmp_path / "n.mid"
    pattern_to_midi(P, 120, f)
    notes = {m.note for t in mido.MidiFile(f).tracks for m in t if m.type == "note_on"}
    assert notes == {36, 38, 42, 46}
    assert all(m.channel == 9 for t in mido.MidiFile(f).tracks for m in t if m.type == "note_on")
