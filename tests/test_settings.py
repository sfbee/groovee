from pathlib import Path

from groovee import settings
from groovee.paths import app_support_dir


def test_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    s = settings.Settings(library_paths=[Path("/a"), Path("/b")], bpm=170, artist_genres={"X": "hardcore"})
    settings.save(s)
    s2 = settings.load()
    assert s2.library_paths == [Path("/a"), Path("/b")] and s2.bpm == 170
    assert settings.genre_for(s2, "X") == "hardcore"


def test_missing_file_gives_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    s = settings.load()
    assert s.library_paths == [] and s.bpm == 180 and s.bars == 1
    assert not s.allow_fills and not s.allow_toms and s.allow_open_hats


def test_corrupt_json_gives_defaults_and_keeps_backup(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    (app_support_dir() / "settings.json").write_text("{broken")
    s = settings.load()
    assert s.bpm == 180
    assert list(tmp_path.glob("settings.json.bak*"))


def test_default_genre_table_applies(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    s = settings.load()
    assert settings.genre_for(s, "Dillinger Four") == "pop-punk"
    assert settings.genre_for(s, "Minor Threat") == "hardcore"
    assert settings.genre_for(s, "Nobody") == "unknown"


def test_enable_ableton_mcp_defaults_off_and_persists(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    s = settings.load()
    assert s.enable_ableton_mcp is False
    s.enable_ableton_mcp = True; settings.save(s)
    assert settings.load().enable_ableton_mcp is True


def test_play_sound_defaults_on_and_persists(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    s = settings.load()
    assert s.play_sound is True
    s.play_sound = False; settings.save(s)
    assert settings.load().play_sound is False


def test_bars_clamped_to_one_through_four(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    from groovee.paths import app_support_dir
    (app_support_dir() / "settings.json").write_text('{"bars": 9}')
    assert settings.load().bars == 4
    (app_support_dir() / "settings.json").write_text('{"bars": 0}')
    assert settings.load().bars == 1
