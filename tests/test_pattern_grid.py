from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest

from groovee.app.pattern_grid import PatternGrid

KICK, SNARE = 0, 1
P = (tuple([1] + [0] * 15), tuple([2 if i == 4 else 0 for i in range(16)]))


def grid(qtbot, pattern=P):
    g = PatternGrid(); qtbot.addWidget(g); g.resize(700, 200)
    g.set_pattern(pattern)
    return g


def test_click_on_empty_cell_adds_note_and_emits(qtbot):
    g = grid(qtbot)
    with qtbot.waitSignal(g.changed) as sig:
        qtbot.mouseClick(g, Qt.LeftButton, pos=g.cell_rect(KICK, 0, 4).center())
    assert sig.args[0][0][4] & 1 and sig.args[0][0][0] & 1  # new kick on step 4, existing one untouched
    assert g.pattern[0][4] & 1


def test_click_on_note_removes_it(qtbot):
    g = grid(qtbot)
    qtbot.mouseClick(g, Qt.LeftButton, pos=g.cell_rect(KICK, 0, 0).center())
    assert g.pattern[0][0] == 0


def test_click_targets_the_right_bar_and_piece(qtbot):
    g = grid(qtbot)
    qtbot.mouseClick(g, Qt.LeftButton, pos=g.cell_rect(SNARE, 1, 4).center())
    assert g.pattern[1][4] == 0 and g.pattern[0][4] == 0  # removed in bar 2 only


def test_click_outside_cells_does_nothing(qtbot):
    g = grid(qtbot)
    with qtbot.assertNotEmitted(g.changed):
        qtbot.mouseClick(g, Qt.LeftButton, pos=QPoint(2, 1))


def test_no_pattern_ignores_clicks(qtbot):
    g = PatternGrid(); qtbot.addWidget(g); g.resize(700, 200)
    with qtbot.assertNotEmitted(g.changed):
        qtbot.mouseClick(g, Qt.LeftButton, pos=g.rect().center())


def test_handles_four_bars_within_width(qtbot):
    g = grid(qtbot, P * 2)
    assert g.cell_rect(6, 3, 15).right() <= g.width()


def drag(qtbot, g, start, end):
    """Press at start, move along the line to end with the button held, release."""
    QTest.mousePress(g, Qt.LeftButton, Qt.NoModifier, start)
    n = 20
    for i in range(1, n + 1):
        p = QPoint(start.x() + (end.x() - start.x()) * i // n, start.y() + (end.y() - start.y()) * i // n)
        g.mouseMoveEvent(QMouseEvent(QEvent.MouseMove, QPointF(p), QPointF(g.mapToGlobal(p)),
                                     Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    QTest.mouseRelease(g, Qt.LeftButton, Qt.NoModifier, end)


def test_dragging_across_empty_cells_turns_them_all_on_with_one_change(qtbot):
    g = grid(qtbot)
    emitted = []
    g.changed.connect(emitted.append)
    drag(qtbot, g, g.cell_rect(2, 0, 1).center(), g.cell_rect(2, 0, 7).center())
    assert all(g.pattern[0][s] & 4 for s in range(1, 8))
    assert len(emitted) == 1  # the beat restarts once, when the mouse is released


def test_dragging_starting_on_a_note_erases_what_it_crosses(qtbot):
    g = grid(qtbot, (tuple([4] * 16), tuple([4] * 16)))
    drag(qtbot, g, g.cell_rect(2, 0, 2).center(), g.cell_rect(2, 0, 6).center())
    assert [g.pattern[0][s] for s in range(16)] == [4, 4, 0, 0, 0, 0, 0, 4] + [4] * 8


def test_dragging_straight_down_paints_the_same_step_in_every_row_crossed(qtbot):
    g = grid(qtbot)
    drag(qtbot, g, g.cell_rect(2, 0, 3).center(), g.cell_rect(5, 0, 3).center())
    assert all(g.pattern[0][3] & (1 << bit) for bit in (2, 3, 4, 5))
    assert not g.pattern[0][3] & (1 << 6) and not g.pattern[0][2] & (1 << 3)


def test_dragging_diagonally_paints_a_connected_line_across_rows(qtbot):
    g = grid(qtbot)
    drag(qtbot, g, g.cell_rect(2, 0, 2).center(), g.cell_rect(5, 0, 8).center())
    on = {(bit, s) for bit in range(2, 6) for s in range(16) if g.pattern[0][s] & (1 << bit)}
    assert (2, 2) in on and (5, 8) in on
    assert {bit for bit, _ in on} == {2, 3, 4, 5}


def test_dragging_up_erases_notes_in_rows_above(qtbot):
    full = tuple([0b1111111] * 16)
    g = grid(qtbot, (full, full))
    drag(qtbot, g, g.cell_rect(4, 0, 5).center(), g.cell_rect(1, 0, 5).center())
    assert all(not g.pattern[0][5] & (1 << bit) for bit in (1, 2, 3, 4))
    assert g.pattern[0][5] & 1 and g.pattern[0][5] & (1 << 5)


def test_drag_continues_into_the_next_bar(qtbot):
    g = grid(qtbot)
    drag(qtbot, g, g.cell_rect(2, 0, 14).center(), g.cell_rect(2, 1, 2).center())
    assert g.pattern[0][15] & 4 and g.pattern[1][0] & 4 and g.pattern[1][2] & 4


def click(g, bit, bar, step):
    qtbot_click = QTest.mouseClick
    qtbot_click(g, Qt.LeftButton, Qt.NoModifier, g.cell_rect(bit, bar, step).center())


def test_undo_and_redo_step_through_edits_and_emit_changed(qtbot):
    g = grid(qtbot)
    click(g, 2, 0, 1); click(g, 2, 0, 2)
    emitted = []
    g.changed.connect(emitted.append)
    g.undo()
    assert g.pattern[0][1] & 4 and not g.pattern[0][2] & 4
    g.undo()
    assert g.pattern == P
    g.redo()
    assert g.pattern[0][1] & 4 and not g.pattern[0][2] & 4
    assert len(emitted) == 3 and emitted[-1] == g.pattern


def test_a_whole_drag_is_one_undo_step(qtbot):
    g = grid(qtbot)
    drag(qtbot, g, g.cell_rect(2, 0, 1).center(), g.cell_rect(2, 0, 7).center())
    g.undo()
    assert g.pattern == P


def test_new_edit_after_undo_clears_redo(qtbot):
    g = grid(qtbot)
    click(g, 2, 0, 1)
    g.undo()
    assert g.can_redo()
    click(g, 2, 0, 5)
    assert not g.can_redo()


def test_undo_with_nothing_to_undo_is_harmless(qtbot):
    g = grid(qtbot)
    with qtbot.assertNotEmitted(g.changed):
        g.undo(); g.redo()
    assert g.pattern == P and not g.can_undo() and not g.can_redo()


def test_set_pattern_starts_a_fresh_history(qtbot):
    g = grid(qtbot)
    click(g, 2, 0, 1)
    g.set_pattern(P)
    assert not g.can_undo() and not g.can_redo()


def test_history_changed_signal_tracks_availability(qtbot):
    g = grid(qtbot)
    with qtbot.waitSignal(g.history_changed):
        click(g, 2, 0, 1)
    assert g.can_undo()


# -- the guitar riff row ------------------------------------------------------
RIFF = tuple(1.0 if i in (0, 3, 6, 8, 10, 14) else 0.0 for i in range(16)) + tuple([0.0] * 16)


def test_riff_row_adds_a_row_above_the_drums_and_shifts_the_cells_down(qtbot):
    g = grid(qtbot)
    before, h = g.cell_rect(KICK, 0, 0).top(), g.minimumHeight()
    g.set_riff(RIFF)
    assert g.cell_rect(KICK, 0, 0).top() > before and g.minimumHeight() > h
    g.set_riff(None)
    assert g.cell_rect(KICK, 0, 0).top() == before and g.minimumHeight() == h


def test_cells_still_click_correctly_with_the_riff_row_showing(qtbot):
    g = grid(qtbot)
    g.set_riff(RIFF)
    qtbot.mouseClick(g, Qt.LeftButton, pos=g.cell_rect(2, 0, 3).center())
    assert g.pattern[0][3] & 4


def test_clicking_the_riff_row_changes_nothing(qtbot):
    g = grid(qtbot)
    g.set_riff(RIFF)
    with qtbot.assertNotEmitted(g.changed):
        qtbot.mouseClick(g, Qt.LeftButton, pos=g.riff_rect(0, 3).center())
    assert g.pattern == P


def test_a_riff_of_the_wrong_length_is_ignored(qtbot):
    g = grid(qtbot)
    g.set_riff(tuple([1.0] * 7))
    assert g.riff is None


def test_riff_row_paints(qtbot):
    g = grid(qtbot); g.set_riff(RIFF)
    img = g.grab().toImage()
    assert len({img.pixel(x, g.riff_rect(0, 0).center().y()) for x in range(0, g.width(), 3)}) > 2


def test_dragging_down_still_tracks_rows_when_the_riff_row_is_showing(qtbot):
    g = grid(qtbot); g.set_riff(RIFF)
    drag(qtbot, g, g.cell_rect(2, 0, 3).center(), g.cell_rect(5, 0, 3).center())
    assert all(g.pattern[0][3] & (1 << bit) for bit in (2, 3, 4, 5)) and not g.pattern[0][3] & (1 << 6)
