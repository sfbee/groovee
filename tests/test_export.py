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


def test_kit_levels_become_note_velocities(tmp_path):
    from groovee.kit import PieceKit, default_kit
    k = default_kit(); k["kick"] = PieceKit(level=50); k["snare"] = PieceKit(level=127)
    f = tmp_path / "v.mid"
    pattern_to_midi(P, 120, f, kit=k)
    vel = {}
    for t in mido.MidiFile(f).tracks:
        for m in t:
            if m.type == "note_on" and m.velocity: vel[m.note] = m.velocity
    assert vel[36] == 50 and vel[38] == 127 and vel[42] == 100


def test_default_velocity_is_unchanged_without_kit(tmp_path):
    f = tmp_path / "d.mid"; pattern_to_midi(P, 120, f)
    assert {m.velocity for t in mido.MidiFile(f).tracks for m in t if m.type == "note_on" and m.velocity} == {100}
