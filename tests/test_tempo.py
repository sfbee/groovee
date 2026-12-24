import mido

from groovee.drums.tempo import extract_tempo

K = 36


def test_single_tempo(midi_factory):
    p = midi_factory("a.mid", [[(0, K)]] * 4, bpm=187)
    assert extract_tempo(p) == 187


def test_dominant_tempo_wins_by_duration(tmp_path):
    m = mido.MidiFile(ticks_per_beat=480); t = mido.MidiTrack(); m.tracks.append(t)
    t.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(100), time=0))
    t.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(200), time=480 * 4))       # 4 beats at 100
    t.append(mido.MetaMessage("end_of_track", time=480 * 40))                              # 40 beats at 200
    p = tmp_path / "b.mid"; m.save(p)
    assert extract_tempo(p) == 200


def test_no_tempo_event_or_corrupt_file_gives_none(tmp_path, midi_factory):
    assert extract_tempo(midi_factory("n.mid", [[(0, K)]])) is None
    bad = tmp_path / "bad.mid"; bad.write_bytes(b"junk")
    assert extract_tempo(bad) is None
