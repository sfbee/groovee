from groovee.data.dataset import build_dataset
from groovee.data.tokens import Vocab
from groovee.library.scanner import Song
from groovee.settings import Settings

K, S, H, TOM = 36, 38, 42, 45
GROOVE = [(0, K), (0, H), (2, H), (4, S), (4, H), (6, H), (8, K), (8, H), (10, H), (12, S), (12, H), (14, H)]


def make_songs(midi_factory, n, artist="A", extra_bars=None, prefix="s"):
    songs = []
    for i in range(n):
        bars = [GROOVE] * 4 + (extra_bars or [])
        p = midi_factory(f"{prefix}{i}.mid", bars)
        songs.append(Song(p, artist, f"{prefix}{i}", False))
    return songs


def test_split_is_by_song_no_leakage(midi_factory):
    songs = make_songs(midi_factory, 16)
    vocab = Vocab.build(["A"], ["pop-punk"])
    b = build_dataset(songs, Settings(), vocab)
    assert b.train and b.val
    assert not ({e.song for e in b.train} & {e.song for e in b.val})


def test_fill_bars_excluded_from_windows(midi_factory):
    fill = [(0, K), (12, TOM), (13, TOM), (14, TOM), (15, TOM)]
    songs = make_songs(midi_factory, 1, extra_bars=[fill, fill])
    b = build_dataset(songs, Settings(), Vocab.build(["A"], []))
    assert all(not (m & (1 << 6)) for e in b.train + b.val for bar in e.pattern for m in bar)


def test_windows_do_not_span_a_fill(midi_factory):
    fill = [(0, K), (12, TOM), (13, TOM), (14, TOM), (15, TOM)]
    p = midi_factory("w.mid", [GROOVE, fill, GROOVE])
    b = build_dataset([Song(p, "A", "w", False)], Settings(), Vocab.build(["A"], []))
    two_bar = [e for e in b.train + b.val if len(e.pattern) == 2]
    assert two_bar == []


def test_stats_counts_per_artist(midi_factory):
    songs = make_songs(midi_factory, 2, "A") + make_songs(midi_factory, 1, "B", prefix="b")
    b = build_dataset(songs, Settings(), Vocab.build(["A", "B"], []))
    assert b.stats == {"A": 8, "B": 4}


def test_genre_comes_from_settings(midi_factory):
    songs = make_songs(midi_factory, 1, "Weezer")
    b = build_dataset(songs, Settings(), Vocab.build(["Weezer"], ["indie-rock"]))
    assert {e.genre for e in b.train + b.val} == {"indie-rock"}


def test_non_driving_bars_excluded_from_training(midi_factory):
    halftime = [(0, K), (0, H), (2, H), (6, S), (10, S), (14, S), (4, H), (8, H)]  # snare off the backbone
    p = midi_factory("h.mid", [GROOVE, halftime, GROOVE])
    b = build_dataset([Song(p, "A", "h", False)], Settings(), Vocab.build(["A"], []))
    from groovee.drums.groove import is_driving
    assert b.train and all(is_driving(bar) for e in b.train + b.val for bar in e.pattern)
    assert all(len(e.pattern) == 1 for e in b.train + b.val)  # the bad bar splits the 2-bar window


def test_windows_of_one_to_four_bars(midi_factory):
    p = midi_factory("five.mid", [GROOVE] * 5)
    b = build_dataset([Song(p, "A", "five", False)], Settings(), Vocab.build(["A"], []))
    from collections import Counter
    assert Counter(len(e.pattern) for e in b.train + b.val) == {1: 5, 2: 4, 3: 3, 4: 2}
