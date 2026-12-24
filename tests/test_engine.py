import pytest

from groovee import engine as E
from groovee.model.generate import GenerationOptions, NotTrained
from groovee.settings import Settings

K, S, H = 36, 38, 42
GROOVE = [(0, K), (0, H), (2, H), (4, S), (4, H), (6, H), (8, K), (8, H), (10, H), (12, S), (12, H), (14, H)]
FAST = dict(device="cpu", max_epochs=2, d_model=32, n_layers=2, n_heads=2)


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path / "home"))


def lib(tmp_path, artist="A", n=3, name="lib"):
    d = tmp_path / name / artist
    d.mkdir(parents=True, exist_ok=True)
    from conftest import make_midi
    for i in range(n):
        make_midi(d / f"song{i}.mid", [GROOVE] * 4)
    return tmp_path / name


def make_engine(tmp_path, **kw):
    return E.Engine(Settings(library_paths=[lib(tmp_path, **kw)]), train_kwargs=FAST)


def count_trains(monkeypatch):
    calls = []
    real = E.train
    monkeypatch.setattr(E, "train", lambda *a, **k: calls.append(1) or real(*a, **k))
    return calls


def test_no_retrain_when_fingerprint_same(tmp_path, monkeypatch):
    calls = count_trains(monkeypatch)
    eng = make_engine(tmp_path)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    eng2 = E.Engine(eng.settings, train_kwargs=FAST)
    eng2.refresh_library(); eng2.ensure_trained(lambda f: None)
    assert len(calls) == 1 and eng2.ready


def test_retrain_when_library_changes(tmp_path, monkeypatch):
    calls = count_trains(monkeypatch)
    eng = make_engine(tmp_path)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    lib(tmp_path, artist="B", n=2)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    assert len(calls) == 2 and set(eng.artists()) == {"A", "B"}


def test_generate_before_ready_raises_NotTrained(tmp_path):
    eng = make_engine(tmp_path)
    with pytest.raises(NotTrained):
        eng.generate(eng.make_options("A"))


def test_empty_library_yields_no_artists_and_message(tmp_path):
    eng = E.Engine(Settings(), train_kwargs=FAST)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    assert eng.artists() == [] and "folder" in eng.message.lower() and not eng.ready


def test_missing_folder_warns_but_other_folders_work(tmp_path):
    s = Settings(library_paths=[tmp_path / "gone", lib(tmp_path)])
    eng = E.Engine(s, train_kwargs=FAST)
    res = eng.refresh_library(); eng.ensure_trained(lambda f: None)
    assert res.warnings and eng.ready


def test_corrupt_files_counted_in_skipped(tmp_path):
    root = lib(tmp_path)
    (root / "A" / "junk.mid").write_bytes(b"garbage")
    eng = E.Engine(Settings(library_paths=[root]), train_kwargs=FAST)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    assert any(p.name == "junk.mid" for p, _ in eng.skipped) and eng.ready


def test_generate_after_training_respects_style_and_flags(tmp_path):
    eng = make_engine(tmp_path)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    opts = eng.make_options("A", bars=2)
    assert opts.artist == "A" and opts.bars == 2
    r = eng.generate(opts)
    assert len(r.pattern) == 2


def test_make_options_maps_genre_name_to_genre(tmp_path):
    eng = make_engine(tmp_path)
    eng.settings.artist_genres["A"] = "pop-punk"
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    o = eng.make_options("pop-punk")
    assert o.artist is None and o.genre == "pop-punk"
    assert eng.make_options("A").genre == "pop-punk"


def test_common_grooves_are_allowed_but_rare_ones_are_protected(tmp_path):
    from conftest import make_midi
    d = tmp_path / "idiom" / "A"; d.mkdir(parents=True)
    rare = [(0, K), (0, H), (2, H), (4, S), (4, H), (6, H), (7, K), (8, H), (10, H), (12, S), (12, H), (14, H)]
    for i in range(4):
        make_midi(d / f"common{i}.mid", [GROOVE] * 2)       # same groove in 4 songs = an idiom
    make_midi(d / "unique.mid", [rare] * 2)                  # one song only = distinctive
    eng = E.Engine(Settings(library_paths=[tmp_path / "idiom"]), train_kwargs=FAST)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    from groovee.drums.extract import extract_bars
    common = (extract_bars(d / "common0.mid")[0],)
    unique = (extract_bars(d / "unique.mid")[0],)
    assert common not in eng._training_patterns
    assert unique in eng._training_patterns


def test_consecutive_generates_do_not_repeat_recent_beats(tmp_path):
    eng = make_engine(tmp_path)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    seen = [eng.generate(eng.make_options("A", seed=1)).pattern for _ in range(4)]  # same seed on purpose
    assert len(set(seen)) == 4


def tempo_lib(tmp_path):
    from conftest import make_midi
    root = tmp_path / "tempos"
    for artist, bpms in (("Fast", (200, 204, 196)), ("Slow", (140, 150, 145))):
        d = root / artist; d.mkdir(parents=True)
        for i, b in enumerate(bpms):
            make_midi(d / f"s{i}.mid", [GROOVE] * 4, bpm=b)
    return root


def test_suggested_bpm_for_artist_and_genre(tmp_path):
    s = Settings(library_paths=[tempo_lib(tmp_path)], artist_genres={"Fast": "pop-punk", "Slow": "pop-punk"})
    eng = E.Engine(s, train_kwargs=FAST)
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    assert eng.suggested_bpm("Fast") == 200 and eng.suggested_bpm("Slow") == 145
    assert eng.suggested_bpm("pop-punk") == 173  # median of the six song tempos (140 145 150 196 200 204)
    assert eng.suggested_bpm("Nobody") is None


def test_make_options_carries_disabled_pieces_from_kit_settings(tmp_path):
    eng = make_engine(tmp_path)
    eng.settings.kit = {"crash": {"enabled": False}, "ride": {"enabled": False}}
    eng.refresh_library(); eng.ensure_trained(lambda f: None)
    assert eng.make_options("A").disabled_bits == (1 << 4) | (1 << 5)
