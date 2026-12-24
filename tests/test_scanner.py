from pathlib import Path

from groovee.library.scanner import normalize_title, scan


def touch(p: Path):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"MThd")
    return p


def test_dedupes_prefers_human_over_ai(tmp_path):
    touch(tmp_path / "D4" / "A Jingle For The Product.mid")
    touch(tmp_path / "D4" / "A Jingle for the Product (AI).mid")
    r = scan([tmp_path])
    assert len(r.songs) == 1 and not r.songs[0].is_ai


def test_ai_kept_when_only_version(tmp_path):
    touch(tmp_path / "D4" / "Noble Stabbings (AI).mid")
    r = scan([tmp_path])
    assert len(r.songs) == 1 and r.songs[0].is_ai


def test_artist_is_parent_folder(tmp_path):
    touch(tmp_path / "Weezer" / "Buddy Holly.mid")
    assert scan([tmp_path]).songs[0].artist == "Weezer"


def test_missing_folder_warns_not_raises(tmp_path):
    r = scan([tmp_path / "nope"])
    assert r.songs == [] and len(r.warnings) == 1


def test_multiple_folders_merged(tmp_path):
    touch(tmp_path / "a" / "X" / "one.mid")
    touch(tmp_path / "b" / "Y" / "two.mid")
    r = scan([tmp_path / "a", tmp_path / "b"])
    assert {s.artist for s in r.songs} == {"X", "Y"}


def test_unicode_and_curly_quote_titles_normalize():
    assert normalize_title("‘Jingle’ for the Product (AI).mid") == normalize_title("Jingle For The Product.MID")
    assert normalize_title("Café Déjà Vu.mid") == "café déjà vu"


def test_non_midi_ignored(tmp_path):
    touch(tmp_path / "X" / "notes.txt")
    touch(tmp_path / "X" / "song.MIDI")
    assert len(scan([tmp_path]).songs) == 1


def test_artist_is_first_folder_under_root_even_when_nested(tmp_path):
    touch(tmp_path / "Weezer" / "midi" / "Buddy Holly.mid")
    assert scan([tmp_path]).songs[0].artist == "Weezer"


def test_artist_uses_root_name_when_root_is_artist_folder(tmp_path):
    root = tmp_path / "Weezer"
    touch(root / "midi" / "Buddy Holly.mid")
    touch(root / "Say It Ain't So.mid")
    assert {s.artist for s in scan([root]).songs} == {"Weezer"}
