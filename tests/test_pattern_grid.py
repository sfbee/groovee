from PySide6.QtCore import QPoint, Qt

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
