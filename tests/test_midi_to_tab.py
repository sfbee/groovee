import pytest

from groovee.drums.extract import extract_bars
from groovee.drums.text_tab import TabError, midi_to_tab, parse_tab, tab_to_midi
from conftest import make_midi

K, S, H, OH, CR, RD, T = 36, 38, 42, 46, 49, 51, 45
GROOVE = [(0, K), (0, H), (2, H), (4, S), (4, H), (6, H), (8, K), (8, H), (10, H), (12, S), (12, H), (14, H)]


def test_basic_midi_becomes_aligned_tab_with_tempo(tmp_path):
    p = make_midi(tmp_path / "a.mid", [GROOVE], bpm=170)
    text = midi_to_tab(p)
    assert "tempo: 170" in text
    lines = {l.split("|")[0].strip(): l for l in text.splitlines() if "|" in l}
    assert lines["HH"] == "HH|x-x-x-x-x-x-x-x-|"
    assert lines["SD"] == "SD|----o-------o---|"
    assert lines["BD"] == "BD|o-------o-------|"


def test_drums_are_listed_cymbals_first_and_unused_ones_are_left_out(tmp_path):
    bar = GROOVE + [(0, CR), (2, RD), (12, T), (14, OH)]
    text = midi_to_tab(make_midi(tmp_path / "a.mid", [bar]))
    order = [l.split("|")[0].strip() for l in text.splitlines() if "|" in l]
    assert order == ["CC", "RD", "HH", "OH", "T", "SD", "BD"]
    plain = midi_to_tab(make_midi(tmp_path / "b.mid", [GROOVE]))
    assert [l.split("|")[0].strip() for l in plain.splitlines() if "|" in l] == ["HH", "SD", "BD"]


def test_midi_round_trip_keeps_every_bar(tmp_path):
    bars = [GROOVE, GROOVE + [(0, CR), (14, OH)], [(0, K), (4, S), (6, T), (8, K), (12, S)]]
    src = make_midi(tmp_path / "src.mid", bars, bpm=150)
    back = tab_to_midi(midi_to_tab(src), tmp_path / "back.mid")
    assert extract_bars(back) == extract_bars(src)


def test_tab_round_trip_every_shipped_example(tmp_path):
    from pathlib import Path
    for ex in sorted((Path(__file__).parent.parent / "examples" / "drum-tabs").glob("*.txt")):
        first = tab_to_midi(ex.read_text(), tmp_path / f"{ex.stem}-1.mid")
        second = tab_to_midi(midi_to_tab(first), tmp_path / f"{ex.stem}-2.mid")
        assert extract_bars(second) == extract_bars(first), ex.name


def test_four_bars_per_section_and_identical_sections_collapse_into_repeat(tmp_path):
    text = midi_to_tab(make_midi(tmp_path / "a.mid", [GROOVE] * 8))
    assert text.count("repeat: 2") == 1
    assert text.count("|") == 3 * 5  # one section of 4 bars: 3 lines x (4 bars + 1 closing bar line)
    assert len(extract_bars(tab_to_midi(text, tmp_path / "b.mid"))) == 8


def test_different_sections_stay_separate_and_a_short_last_section_is_kept(tmp_path):
    other = [(0, K), (4, S), (8, K), (12, S), (0, H), (4, H), (8, H), (12, H)]
    src = make_midi(tmp_path / "a.mid", [GROOVE] * 4 + [other] * 4 + [GROOVE] * 2)
    text = midi_to_tab(src)
    assert "repeat:" not in text and text.count("\n\n") == 2
    assert extract_bars(tab_to_midi(text, tmp_path / "b.mid")) == extract_bars(src)


def test_songsterr_style_main_hat_on_note_46_reads_as_closed_hat(tmp_path):
    bar = [(s, OH) for s in range(0, 16, 2)] + [(0, K), (4, S), (8, K), (12, S)]
    text = midi_to_tab(make_midi(tmp_path / "a.mid", [bar]))
    assert "HH|x-x-x-x-x-x-x-x-|" in text and "OH|" not in text


def test_file_without_usable_drums_is_a_plain_error(tmp_path):
    p = make_midi(tmp_path / "empty.mid", [])
    with pytest.raises(TabError, match="no 4/4 drum"):
        midi_to_tab(p)


def test_missing_tempo_is_omitted(tmp_path):
    assert "tempo:" not in midi_to_tab(make_midi(tmp_path / "a.mid", [GROOVE]))


def test_output_parses_back_with_the_same_tempo(tmp_path):
    song = parse_tab(midi_to_tab(make_midi(tmp_path / "a.mid", [GROOVE], bpm=133)))
    assert song.tempos[0][1] == 133


def test_drumtab_cli_converts_in_both_directions_by_extension(tmp_path, capsys):
    from groovee.drumtab import main
    mid = make_midi(tmp_path / "song.mid", [GROOVE], bpm=170)
    assert main([str(mid), "-o", str(tmp_path / "out")]) == 0
    txt = tmp_path / "out" / "song.txt"
    assert "BD|o-------o-------|" in txt.read_text()
    assert main([str(txt), "-o", str(tmp_path / "back")]) == 0
    assert extract_bars(tmp_path / "back" / "song.mid") == extract_bars(mid)


def test_drumtab_cli_reports_unusable_files_and_unknown_types(tmp_path, capsys):
    from groovee.drumtab import main
    empty = make_midi(tmp_path / "empty.mid", [])
    odd = tmp_path / "notes.pdf"; odd.write_text("x")
    assert main([str(empty), str(odd)]) == 1
    err = capsys.readouterr().err
    assert "empty.mid" in err and "notes.pdf" in err


# -- bars <-> text, used by the tab editor ------------------------------------
from groovee.drums.text_tab import bars_to_tab, parse_tab_bars


def test_bars_to_tab_matches_what_midi_to_tab_writes(tmp_path):
    src = make_midi(tmp_path / "a.mid", [GROOVE] * 5, bpm=170)
    assert bars_to_tab(extract_bars(src), 170) == midi_to_tab(src)


def test_bars_to_tab_without_tempo_or_bars():
    assert "tempo" not in bars_to_tab([tuple([1] + [0] * 15)], None)
    assert bars_to_tab([], 120) == "tempo: 120\n"


def test_parse_tab_bars_returns_bars_and_first_tempo():
    bars, bpm = parse_tab_bars("tempo: 150\nHH|x-x-x-x-x-x-x-x-|\nBD|o-------o-------|\nSD|----o-------o---|\n")
    assert bpm == 150 and len(bars) == 1
    assert bars[0][0] == 1 | 4 and bars[0][4] == 2 | 4 and bars[0][2] == 4


def test_parse_tab_bars_reads_the_text_the_editor_shows(tmp_path):
    src = make_midi(tmp_path / "a.mid", [GROOVE, GROOVE + [(0, CR), (14, OH), (6, T)]] * 3, bpm=140)
    bars, bpm = parse_tab_bars(bars_to_tab(extract_bars(src), 140))
    assert bars == extract_bars(src) and bpm == 140


def test_parse_tab_bars_expands_repeats_and_has_no_tempo_when_absent():
    bars, bpm = parse_tab_bars("repeat: 3\nBD|o---------------|\n")
    assert len(bars) == 3 and bpm is None
