import pytest
from PySide6.QtCore import Qt

from groovee.app.tab_editor import TabEditor
from groovee.drums.extract import extract_bars
from groovee.drums.text_tab import tab_to_midi
from conftest import make_midi

K, S, H = 36, 38, 42
GROOVE = [(0, K), (0, H), (2, H), (4, S), (4, H), (6, H), (8, K), (8, H), (10, H), (12, S), (12, H), (14, H)]
ROCK = "tempo: 170\nHH|x-x-x-x-x-x-x-x-|\nSD|----o-------o---|\nBD|o-------o-------|\n"


class FakePlayer:
    def __init__(self):
        self.calls = []

    def start(self, pattern, bpm):
        self.calls.append((pattern, bpm)); return True

    def stop(self):
        self.calls.append("stop")


@pytest.fixture
def editor(qtbot):
    ed = TabEditor(FakePlayer())
    qtbot.addWidget(ed)
    ed.resize(760, 700)
    return ed


def click(qtbot, ed, bar, bit, step):
    g = ed.grids[bar // 4]
    qtbot.mouseClick(g, Qt.LeftButton, pos=g.cell_rect(bit, bar % 4, step).center())


def test_starts_with_four_empty_bars_and_a_tempo(editor):
    assert len(editor.bars) == 4 and not any(m for b in editor.bars for m in b)
    assert len(editor.grids) == 1 and editor.bpm_spin.value() == 180
    assert "tempo: 180" in editor.text_view.toPlainText()


def test_clicking_a_cell_edits_the_bars_and_the_text_view(qtbot, editor):
    click(qtbot, editor, 0, 0, 0)  # kick on 1
    click(qtbot, editor, 1, 1, 4)  # snare, second bar
    assert editor.bars[0][0] == 1 and editor.bars[1][4] == 2
    text = editor.text_view.toPlainText()
    assert "BD|o---------------|----------------|" in text and "SD|----------------|----o-----" in text


def test_undo_and_redo_restore_bars_and_text(qtbot, editor):
    click(qtbot, editor, 0, 0, 0); click(qtbot, editor, 0, 1, 4)
    editor.undo()
    assert editor.bars[0][4] == 0 and editor.bars[0][0] == 1
    editor.undo()
    assert editor.bars[0][0] == 0 and not editor.undo_btn.isEnabled()
    editor.redo()
    assert editor.bars[0][0] == 1 and "BD|o" in editor.text_view.toPlainText()
    click(qtbot, editor, 0, 2, 2)
    assert not editor.redo_btn.isEnabled()


def test_a_drag_across_cells_is_one_undo_step(qtbot, editor):
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest
    g = editor.grids[0]
    a, b = g.cell_rect(2, 0, 0).center(), g.cell_rect(2, 0, 6).center()
    QTest.mousePress(g, Qt.LeftButton, Qt.NoModifier, a)
    g.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, QPointF(b), QPointF(g.mapToGlobal(b)), Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    QTest.mouseRelease(g, Qt.LeftButton, Qt.NoModifier, b)
    assert sum(1 for m in editor.bars[0] if m & 4) == 7
    editor.undo()
    assert not any(editor.bars[0])


def test_adding_and_removing_bars_with_limits(editor):
    editor.add_bars(4)
    assert len(editor.bars) == 8 and len(editor.grids) == 2
    editor.add_bars(1)
    assert len(editor.bars) == 9 and len(editor.grids) == 3
    editor.remove_bar()
    assert len(editor.bars) == 8
    editor.add_bars(100)
    assert len(editor.bars) == 64
    editor.set_bars([tuple([0] * 16)])
    editor.remove_bar()
    assert len(editor.bars) == 1  # never fewer than one bar


def test_structure_changes_can_be_undone(editor):
    editor.add_bars(4)
    editor.undo()
    assert len(editor.bars) == 4 and len(editor.grids) == 1


def test_tempo_changes_show_in_the_text(editor):
    editor.bpm_spin.setValue(200)
    assert "tempo: 200" in editor.text_view.toPlainText()


def test_play_and_stop_use_the_player_and_edits_restart_playback(qtbot, editor):
    editor.play_btn.click()
    assert editor.player.calls[-1] == (tuple(editor.bars), 180)
    click(qtbot, editor, 0, 0, 0)
    assert editor.player.calls[-1][0] == tuple(editor.bars) and editor.bars[0][0] == 1
    editor.stop_btn.click()
    assert editor.player.calls[-1] == "stop"
    n = len(editor.player.calls)
    click(qtbot, editor, 0, 1, 4)
    assert len(editor.player.calls) == n  # not playing, so edits stay silent


def test_open_text_tab_and_midi_file(editor, tmp_path):
    t = tmp_path / "riff.txt"; t.write_text(ROCK)
    editor.open_file(t)
    assert editor.bpm_spin.value() == 170 and len(editor.bars) == 1 and editor.bars[0][4] == 2 | 4
    m = make_midi(tmp_path / "s.mid", [GROOVE] * 6, bpm=140)
    editor.open_file(m)
    assert len(editor.bars) == 6 and editor.bpm_spin.value() == 140 and len(editor.grids) == 2


def test_a_short_tab_shows_just_its_bars(editor, tmp_path):
    t = tmp_path / "riff.txt"; t.write_text(ROCK)
    editor.open_file(t)
    assert len(editor.grids) == 1 and len(editor.grids[0].pattern) == 1


def test_bad_file_keeps_the_current_bars_and_explains(qtbot, editor, tmp_path):
    click(qtbot, editor, 0, 0, 0)
    bad = tmp_path / "bad.txt"; bad.write_text("XX|o---------------|\n")
    editor.open_file(bad)
    assert editor.bars[0][0] == 1
    assert "line 1" in editor.status_label.text() and "XX" in editor.status_label.text()
    odd = tmp_path / "x.pdf"; odd.write_text("x")
    editor.open_file(odd)
    assert ".txt" in editor.status_label.text()


def test_save_text_and_midi_round_trip(qtbot, editor, tmp_path):
    click(qtbot, editor, 0, 0, 0); click(qtbot, editor, 0, 1, 4); click(qtbot, editor, 2, 2, 2)
    editor.bpm_spin.setValue(155)
    editor.save_text(tmp_path / "out.txt")
    editor.save_midi(tmp_path / "out.mid")
    from groovee.drums.text_tab import parse_tab_bars
    bars, bpm = parse_tab_bars((tmp_path / "out.txt").read_text())
    assert bars == editor.bars and bpm == 155
    assert extract_bars(tmp_path / "out.mid") == editor.bars[:3]  # the file ends at the last note
    assert "Saved" in editor.status_label.text()


def test_save_to_library_writes_into_the_artist_folder_and_asks_groovee_to_retrain(qtbot, tmp_path):
    changed = []
    ed = TabEditor(FakePlayer(), library_paths=lambda: [tmp_path], on_library_changed=lambda: changed.append(1))
    qtbot.addWidget(ed)
    click(qtbot, ed, 0, 0, 0)
    ed.ask_library_target = lambda: (tmp_path, "My Band", "Riff One")
    ed.save_to_library()
    assert (tmp_path / "My Band" / "Riff One.mid").exists() and changed == [1]


@pytest.mark.parametrize("artist, name", [("../evil", "x"), ("My Band", "a/b"), ("", "x"), ("My Band", "  ")])
def test_save_to_library_refuses_unsafe_or_empty_names(qtbot, tmp_path, artist, name):
    changed = []
    ed = TabEditor(FakePlayer(), library_paths=lambda: [tmp_path], on_library_changed=lambda: changed.append(1))
    qtbot.addWidget(ed)
    ed.ask_library_target = lambda: (tmp_path, artist, name)
    ed.save_to_library()
    assert not changed and not list(tmp_path.rglob("*.mid"))
    assert "name" in ed.status_label.text().lower()


def test_save_to_library_without_a_library_folder_explains(qtbot):
    ed = TabEditor(FakePlayer(), library_paths=lambda: [])
    qtbot.addWidget(ed)
    ed.save_to_library()
    assert "library folder" in ed.status_label.text().lower()


def test_starting_bars_and_tempo_can_be_passed_in(qtbot):
    bars = [tuple([1] + [0] * 15)] * 2
    ed = TabEditor(FakePlayer(), bars=bars, bpm=165)
    qtbot.addWidget(ed)
    assert ed.bars == bars and ed.bpm_spin.value() == 165 and not ed.undo_btn.isEnabled()


def test_editor_tap_tempo_button_sets_the_tempo(qtbot, editor):
    from groovee.tap_tempo import TapTempo

    class Clock:
        now = 0.0
        def __call__(self): return self.now
    clock = Clock()
    editor._tap = TapTempo(clock)
    for t in (0.0, 0.5, 1.0):
        clock.now = t
        editor.tap_btn.click()
    assert editor.bpm_spin.value() == 120 and "tempo: 120" in editor.text_view.toPlainText()
