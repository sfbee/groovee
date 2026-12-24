from groovee.favorites import Favorites

P = ((1, 0, 0, 0, 2, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0),)


def test_favorites_persist_across_instances(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    fid = Favorites().add(P, 180, "Nice one", "Dillinger Four")
    items = Favorites().list()
    assert len(items) == 1 and items[0].id == fid and items[0].pattern == P and items[0].bpm == 180


def test_remove_unknown_id_is_noop(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    f = Favorites(); f.add(P, 120, "x", "y")
    f.remove("nope")
    assert len(f.list()) == 1


def test_remove_deletes(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    f = Favorites(); fid = f.add(P, 120, "x", "y")
    f.remove(fid)
    assert f.list() == []


def test_midi_path_writes_file_named_from_label(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    f = Favorites(); fid = f.add(P, 120, "My Beat", "y")
    p = f.midi_path(fid)
    assert p.exists() and p.suffix == ".mid"


def test_corrupt_file_gives_empty_list(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    (tmp_path / "favorites.json").write_text("{nope")
    assert Favorites().list() == []


def test_midi_path_applies_kit_levels(tmp_path, monkeypatch):
    import mido
    from groovee.kit import PieceKit, default_kit
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    f = Favorites(); fid = f.add(P, 120, "Soft kick", "y")
    k = default_kit(); k["kick"] = PieceKit(level=33)
    vel = {m.velocity for t in mido.MidiFile(f.midi_path(fid, kit=k)).tracks for m in t
           if m.type == "note_on" and m.velocity and m.note == 36}
    assert vel == {33}
