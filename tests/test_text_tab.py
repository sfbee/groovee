import mido
import pytest

from groovee.drums.extract import extract_bars
from groovee.drums.groove import is_driving
from groovee.drums.text_tab import TabError, parse_tab, tab_to_midi

K, S, CH, OH, CR, RD, TM = 1, 2, 4, 8, 16, 32, 64

ROCK = """\
tempo: 170
HH|x-x-x-x-x-x-x-x-|
SD|----o-------o---|
BD|o-------o-------|
"""


def notes(path):
    """[(tick, note, velocity)] of note-ons, plus the file."""
    mid = mido.MidiFile(str(path))
    t, out = 0, []
    for m in mid.tracks[0]:
        t += m.time
        if m.type == "note_on" and m.velocity > 0:
            assert m.channel == 9
            out.append((t, m.note, m.velocity))
    return out, mid


def test_basic_groove_lands_on_the_right_ticks_and_tempo(tmp_path):
    out, mid = notes(tab_to_midi(ROCK, tmp_path / "a.mid"))
    assert mid.ticks_per_beat == 480
    tempos = [m.tempo for m in mid.tracks[0] if m.type == "set_tempo"]
    assert tempos == [mido.bpm2tempo(170)]
    assert (0, 36, 100) in out and (960, 36, 100) in out        # kick on 1 and 3
    assert (480, 38, 100) in out and (1440, 38, 100) in out     # snare on 2 and 4
    assert sum(1 for _, n, _ in out if n == 42) == 8            # eight closed hats


def test_converted_file_is_read_back_by_groove_as_a_driving_bar(tmp_path):
    p = tab_to_midi(ROCK + "\n" + ROCK.split("\n", 1)[1], tmp_path / "a.mid")
    bars = extract_bars(p)
    assert len(bars) == 2
    assert bars[0][0] == K | CH and bars[0][4] == S | CH and bars[0][8] == K | CH
    assert all(is_driving(b) for b in bars)


def test_hat_line_x_is_closed_and_o_is_open_and_oh_line_is_open(tmp_path):
    tab = "HH|x-o-x-o-x-o-x-o-|\nOH|--------------x-|\nBD|o---------------|\n"
    out, _ = notes(tab_to_midi(tab, tmp_path / "a.mid"))
    assert sum(1 for _, n, _ in out if n == 42) == 4 and sum(1 for _, n, _ in out if n == 46) == 5


def test_accent_and_ghost_velocities(tmp_path):
    tab = "SD|g-o-O-g-|\n"
    out, _ = notes(tab_to_midi(tab, tmp_path / "a.mid"))
    assert [v for _, _, v in out] == [50, 100, 120, 50]


def test_eight_character_bars_are_eighth_notes(tmp_path):
    out, _ = notes(tab_to_midi("HH|xxxxxxxx|\nBD|o---o---|\n", tmp_path / "a.mid"))
    assert [t for t, n, _ in out if n == 36] == [0, 960]
    assert [t for t, n, _ in out if n == 42] == [i * 240 for i in range(8)]


def test_instrument_names_cymbals_and_toms(tmp_path):
    tab = ("CC|x---------------|\nRD|--x-------------|\nHT|----x-----------|\nMT|------x---------|\n"
           "LT|--------x-------|\nFT|----------x-----|\nT|------------x---|\n")
    out, _ = notes(tab_to_midi(tab, tmp_path / "a.mid"))
    assert {n for _, n, _ in out} == {49, 51, 50, 47, 45, 43}
    bar = extract_bars(tmp_path / "a.mid")[0]
    assert bar[0] & CR and bar[2] & RD and bar[4] & TM and bar[12] & TM


def test_names_are_case_insensitive_and_spacing_is_forgiving(tmp_path):
    tab = "  hh  | x-x-x-x-x-x-x-x- |\nsnare |----o-------o---|\nKick|o-------o-------|\n"
    out, _ = notes(tab_to_midi(tab, tmp_path / "a.mid"))
    assert {n for _, n, _ in out} == {42, 38, 36}


def test_comments_blank_lines_title_and_rests(tmp_path):
    tab = "# my riff\ntitle: Test Song\n\nBD|o...o...o...o...|  # four on the floor\n"
    out, _ = notes(tab_to_midi(tab, tmp_path / "a.mid"))
    assert [t for t, _, _ in out] == [0, 480, 960, 1440]


def test_blocks_continue_the_song_and_repeat_expands(tmp_path):
    tab = ROCK + "repeat: 3\n\nSD|oooo-o--o-o-oooo|\nBD|o---------------|\n"
    p = tab_to_midi(tab, tmp_path / "a.mid")
    bars = extract_bars(p)
    assert len(bars) == 4
    assert bars[0] == bars[1] == bars[2] and bars[3] != bars[0]
    assert bars[3][0] == K | S


def test_repeat_directive_inside_a_block(tmp_path):
    tab = "repeat: 2\nBD|o---------------|\n"
    assert len(extract_bars(tab_to_midi(tab, tmp_path / "a.mid"))) == 2


def test_multi_bar_lines_and_tempo_change_in_a_later_block(tmp_path):
    tab = ("tempo: 120\nBD|o---------------|o---------------|\n\n"
           "tempo: 200\nBD|o---------------|\n")
    p = tab_to_midi(tab, tmp_path / "a.mid")
    _, mid = notes(p)
    t, changes = 0, []
    for m in mid.tracks[0]:
        t += m.time
        if m.type == "set_tempo":
            changes.append((t, round(mido.tempo2bpm(m.tempo))))
    assert changes == [(0, 120), (3840, 200)]
    assert len(extract_bars(p)) == 3


def test_default_tempo_is_120(tmp_path):
    _, mid = notes(tab_to_midi("BD|o---------------|\n", tmp_path / "a.mid"))
    assert [m.tempo for m in mid.tracks[0] if m.type == "set_tempo"] == [mido.bpm2tempo(120)]


def test_trailing_silence_is_kept(tmp_path):
    p = tab_to_midi("BD|o---------------|----------------|\n", tmp_path / "a.mid")
    mid = mido.MidiFile(str(p))
    assert sum(m.time for m in mid.tracks[0]) == 3840


@pytest.mark.parametrize("tab, fragment, line", [
    ("XX|o---------------|\n", "XX", 1),
    ("BD|o--------------|\n", "16", 1),                       # 15 characters
    ("BD|o---------------|\nSD|----o---|\n", "same", 2),      # lines disagree on bar length
    ("BD|o--?------------|\n", "?", 1),
    ("time: 3/4\nBD|o---------------|\n", "4/4", 1),
    ("tempo: fast\nBD|o---------------|\n", "tempo", 1),
    ("BD|o-----------|\n", "12", 1),                         # a 12-character (triplet) bar isn't supported
    ("# nothing here\n", "no drum", None),
    ("tempo: 300\nBD|o---------------|\n", "60", 1),
])
def test_errors_name_the_problem_and_the_line(fragment, tab, line):
    with pytest.raises(TabError) as e:
        parse_tab(tab)
    assert fragment in str(e.value)
    if line is not None:
        assert f"line {line}" in str(e.value)


def test_cli_converts_files_into_an_output_folder_and_reports_bad_ones(tmp_path, capsys):
    from groovee.tab2midi import main
    (tmp_path / "good.txt").write_text(ROCK)
    (tmp_path / "bad.txt").write_text("XX|o---------------|\n")
    out = tmp_path / "out"
    code = main([str(tmp_path / "good.txt"), str(tmp_path / "bad.txt"), "-o", str(out)])
    assert code == 1
    assert (out / "good.mid").exists() and not (out / "bad.mid").exists()
    text = capsys.readouterr()
    assert "good.mid" in text.out and "bad.txt" in text.err and "XX" in text.err


def test_cli_single_file_to_a_named_midi_file(tmp_path):
    from groovee.tab2midi import main
    (tmp_path / "riff.txt").write_text(ROCK)
    assert main([str(tmp_path / "riff.txt"), "-o", str(tmp_path / "My Band" / "Riff.mid")]) == 0
    assert len(extract_bars(tmp_path / "My Band" / "Riff.mid")) == 1


def test_cli_defaults_to_writing_next_to_the_tab(tmp_path):
    from groovee.tab2midi import main
    (tmp_path / "riff.txt").write_text(ROCK)
    assert main([str(tmp_path / "riff.txt")]) == 0
    assert (tmp_path / "riff.mid").exists()


EXAMPLES = sorted((__import__("pathlib").Path(__file__).parent.parent / "examples" / "drum-tabs").glob("*.txt"))


@pytest.mark.parametrize("tab", EXAMPLES, ids=lambda p: p.stem)
def test_shipped_examples_convert_and_groove_reads_them(tab, tmp_path):
    bars = extract_bars(tab_to_midi(tab.read_text(), tmp_path / "x.mid"))
    assert bars
    if tab.stem != "tom-groove":  # no hats or ride, so not a "driving" bar by Groovee's definition
        assert all(is_driving(b) for b in bars)


def test_the_examples_folder_is_not_empty():
    assert len(EXAMPLES) >= 4
