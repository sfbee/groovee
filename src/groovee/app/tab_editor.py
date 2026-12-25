from pathlib import Path

from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QMainWindow, QPlainTextEdit, QPushButton,
    QScrollArea, QSpinBox, QVBoxLayout, QWidget,
)

from ..drums.extract import extract_bars
from ..drums.tempo import extract_tempo
from ..drums.text_tab import TabError, bars_to_tab, parse_tab_bars
from ..export.midi_out import pattern_to_midi
from ..library.names import plain_name
from ..tap_tempo import TapTempo
from .pattern_grid import PatternGrid
from .theme import accent

BARS_PER_GRID = 4
MAX_BARS = 64
EMPTY_BAR = tuple([0] * 16)
TEXT_TYPES = {".txt", ".tab"}
MIDI_TYPES = {".mid", ".midi"}


class TabEditor(QMainWindow):
    """Point-and-click editor for a drum tab of up to 64 bars, with the text tab shown live beside it."""

    def __init__(self, player, library_paths=lambda: [], on_library_changed=lambda: None,
                 bars=None, bpm: int = 180, parent=None):
        super().__init__(parent)
        self.player, self._library_paths, self._on_library_changed = player, library_paths, on_library_changed
        self._bars: list[tuple[int, ...]] = list(bars) if bars else [EMPTY_BAR] * 4
        self._undo: list[list] = []
        self._redo: list[list] = []
        self._playing = False
        self._tap = TapTempo()
        self.grids: list[PatternGrid] = []
        self.setWindowTitle("Groovee Tab Editor")
        self.resize(760, 720)
        root = QWidget(); self.setCentralWidget(root)
        lay = QVBoxLayout(root)

        files = QHBoxLayout()
        for text, slot, colour in (("Open…", self.open_clicked, "ghost"), ("Save text…", self.save_text_clicked, "teal"),
                                   ("Save MIDI…", self.save_midi_clicked, "teal"), ("Add to library…", self.save_to_library, "amber")):
            b = accent(QPushButton(text), colour); b.clicked.connect(slot); files.addWidget(b)
        files.addStretch(); lay.addLayout(files)

        tools = QHBoxLayout()
        self.bpm_spin = QSpinBox(); self.bpm_spin.setRange(60, 260); self.bpm_spin.setValue(max(60, min(260, bpm)))
        tools.addWidget(QLabel("Tempo:")); tools.addWidget(self.bpm_spin); tools.addWidget(QLabel("BPM"))
        self.tap_btn = accent(QPushButton("Tap"), "teal"); self.tap_btn.setToolTip("Tap along to a song to set the tempo.")
        self.tap_btn.clicked.connect(self._tap_clicked); tools.addWidget(self.tap_btn)
        tools.addSpacing(12)
        self.add4_btn = accent(QPushButton("+ 4 bars"), "ghost"); self.add1_btn = accent(QPushButton("+ 1 bar"), "ghost")
        self.remove_btn = accent(QPushButton("− Last bar"), "ghost")
        self.undo_btn = accent(QPushButton("↶ Undo"), "ghost"); self.redo_btn = accent(QPushButton("↷ Redo"), "ghost")
        self.play_btn = accent(QPushButton("▶ Play"), "teal"); self.stop_btn = accent(QPushButton("■ Stop"), "pink")
        for b in (self.add4_btn, self.add1_btn, self.remove_btn, self.undo_btn, self.redo_btn, self.play_btn, self.stop_btn):
            tools.addWidget(b)
        tools.addStretch(); lay.addLayout(tools)
        self.add4_btn.clicked.connect(lambda: self.add_bars(4))
        self.add1_btn.clicked.connect(lambda: self.add_bars(1))
        self.remove_btn.clicked.connect(self.remove_bar)
        self.undo_btn.clicked.connect(self.undo); self.redo_btn.clicked.connect(self.redo)
        self.play_btn.clicked.connect(self.play); self.stop_btn.clicked.connect(self.stop)
        self.bpm_spin.valueChanged.connect(self._tempo_changed)
        QShortcut(QKeySequence.Undo, self, activated=self.undo)
        QShortcut(QKeySequence.Redo, self, activated=self.redo)

        lay.addWidget(QLabel("Click or drag on the squares to add and remove drum hits. Each row is a drum, "
                             "and each square is a 16th note."))
        self._scroll = QScrollArea(); self._scroll.setWidgetResizable(True)
        self._grid_host = QWidget(); self._grid_lay = QVBoxLayout(self._grid_host)
        self._grid_lay.setContentsMargins(0, 0, 0, 0)
        self._scroll.setWidget(self._grid_host)
        lay.addWidget(self._scroll, 3)

        head = QHBoxLayout(); head.addWidget(QLabel("<b>Text tab</b> (updates as you edit)")); head.addStretch()
        copy = QPushButton("Copy text"); copy.clicked.connect(self._copy_text); head.addWidget(copy)
        lay.addLayout(head)
        self.text_view = QPlainTextEdit(); self.text_view.setReadOnly(True)
        self.text_view.setFont(QFont("Menlo", 11)); self.text_view.setLineWrapMode(QPlainTextEdit.NoWrap)
        lay.addWidget(self.text_view, 2)
        self.status_label = QLabel(""); self.status_label.setWordWrap(True); lay.addWidget(self.status_label)
        self._rebuild()

    # -- model ---------------------------------------------------------
    @property
    def bars(self) -> list[tuple[int, ...]]:
        return list(self._bars)

    def text(self) -> str:
        return bars_to_tab(self._bars, self.bpm_spin.value())

    def say(self, message: str):
        self.status_label.setText(message)

    def _snapshot(self):
        self._undo.append(list(self._bars)); self._redo.clear()

    def _rebuild(self):
        """Redraw everything from self._bars: one grid per four bars."""
        while self._grid_lay.count():
            item = self._grid_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.grids = []
        for i in range(0, len(self._bars), BARS_PER_GRID):
            last = min(i + BARS_PER_GRID, len(self._bars))
            self._grid_lay.addWidget(QLabel(f"Bar {i + 1}" if last == i + 1 else f"Bars {i + 1}–{last}"))
            g = PatternGrid(); g.set_pattern(tuple(self._bars[i:last]))
            g.changed.connect(lambda pattern, start=i: self._grid_edited(start, pattern))
            self._grid_lay.addWidget(g); self.grids.append(g)
        self._grid_lay.addStretch()
        self._refresh()

    def _refresh(self):
        self.text_view.setPlainText(self.text())
        self.undo_btn.setEnabled(bool(self._undo)); self.redo_btn.setEnabled(bool(self._redo))
        self.remove_btn.setEnabled(len(self._bars) > 1)
        self.add4_btn.setEnabled(len(self._bars) < MAX_BARS); self.add1_btn.setEnabled(len(self._bars) < MAX_BARS)
        if self._playing:
            self.player.start(tuple(self._bars), self.bpm_spin.value())

    def _grid_edited(self, start: int, pattern):
        self._snapshot()
        self._bars[start:start + len(pattern)] = list(pattern)
        self._refresh()

    def _tap_clicked(self):
        bpm = self._tap.tap()
        if bpm is None:
            self.say("Tap the Tap button along with the beat, a few times, to set the tempo.")
        else:
            self.bpm_spin.setValue(bpm)
            self.say(f"Tapped tempo: {bpm} BPM.")

    def _tempo_changed(self, _):
        self._refresh()

    def set_bars(self, bars, bpm: int | None = None):
        self._snapshot()
        self._bars = list(bars)[:MAX_BARS] or [EMPTY_BAR]
        if bpm:
            self.bpm_spin.blockSignals(True); self.bpm_spin.setValue(max(60, min(260, bpm))); self.bpm_spin.blockSignals(False)
        self._rebuild()

    def add_bars(self, n: int):
        n = min(n, MAX_BARS - len(self._bars))
        if n > 0:
            self._snapshot()
            self._bars += [EMPTY_BAR] * n
            self._rebuild()

    def remove_bar(self):
        if len(self._bars) > 1:
            self._snapshot()
            self._bars.pop()
            self._rebuild()

    def undo(self):
        if self._undo:
            self._redo.append(list(self._bars)); self._bars = self._undo.pop(); self._rebuild()

    def redo(self):
        if self._redo:
            self._undo.append(list(self._bars)); self._bars = self._redo.pop(); self._rebuild()

    # -- playback ------------------------------------------------------
    def play(self):
        self._playing = True
        if not self.player.start(tuple(self._bars), self.bpm_spin.value()):
            self._playing = False
            self.say("No audio output found.")

    def stop(self):
        self._playing = False
        self.player.stop()

    def closeEvent(self, e):
        if self._playing:
            self.stop()
        super().closeEvent(e)

    # -- files ---------------------------------------------------------
    def ask_open(self) -> Path | None:
        p, _ = QFileDialog.getOpenFileName(self, "Open a drum tab or MIDI file", "",
                                           "Drum tabs and MIDI (*.txt *.tab *.mid *.midi)")
        return Path(p) if p else None

    def ask_save(self, kind: str) -> Path | None:
        name, filt = ("drum-tab.txt", "Text tab (*.txt)") if kind == "text" else ("drum-tab.mid", "MIDI (*.mid)")
        p, _ = QFileDialog.getSaveFileName(self, "Save", name, filt)
        return Path(p) if p else None

    def ask_library_target(self):
        roots = [Path(p) for p in self._library_paths()]
        root = roots[0]
        if len(roots) > 1:
            choice, ok = QInputDialog.getItem(self, "Add to library", "Library folder:", [str(r) for r in roots], 0, False)
            if not ok:
                return None
            root = Path(choice)
        artist, ok = QInputDialog.getText(self, "Add to library", "Artist or band name:")
        if not ok:
            return None
        name, ok = QInputDialog.getText(self, "Add to library", "Song name:")
        return (root, artist, name) if ok else None

    def open_clicked(self):
        path = self.ask_open()
        if path:
            self.open_file(path)

    def open_file(self, path: Path):
        path = Path(path)
        kind = path.suffix.lower()
        try:
            if kind in TEXT_TYPES:
                bars, bpm = parse_tab_bars(path.read_text(encoding="utf-8"))
            elif kind in MIDI_TYPES:
                bars, bpm = extract_bars(path), extract_tempo(path)
                if not bars:
                    raise TabError("no 4/4 drum notes found in this file")
            else:
                self.say("Open a .txt or .tab drum tab, or a .mid file."); return
        except (TabError, OSError, UnicodeDecodeError) as e:
            self.say(f"{path.name}: {e}"); return
        note = f" Only the first {MAX_BARS} bars were opened." if len(bars) > MAX_BARS else ""
        self.set_bars(bars, bpm)
        self.say(f"Opened {path.name}. Accents, ghost notes and tempo changes aren't kept.{note}")

    def save_text_clicked(self):
        path = self.ask_save("text")
        if path:
            self.save_text(path)

    def save_midi_clicked(self):
        path = self.ask_save("midi")
        if path:
            self.save_midi(path)

    def save_text(self, path: Path):
        Path(path).write_text(self.text(), encoding="utf-8")
        self.say(f"Saved {Path(path).name}.")

    def save_midi(self, path: Path):
        pattern_to_midi(tuple(self._bars), self.bpm_spin.value(), Path(path))
        self.say(f"Saved {Path(path).name}.")

    def save_to_library(self):
        if not self._library_paths():
            self.say("Add a library folder in Groovee's Settings first, then this beat can go into it.")
            return
        target = self.ask_library_target()
        if not target:
            return
        root, artist, name = target
        artist, name = plain_name(artist), plain_name(name)
        if not artist or not name:
            self.say("Please give the artist and song a plain name (no slashes).")
            return
        dest = Path(root) / artist / f"{name}.mid"
        pattern_to_midi(tuple(self._bars), self.bpm_spin.value(), dest)
        self.say(f"Added {artist} / {name}.mid to your library. Groovee will learn from it now.")
        self._on_library_changed()

    def _copy_text(self):
        QApplication.clipboard().setText(self.text())
        self.say("Copied the text tab.")
