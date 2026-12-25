from pathlib import Path

from PySide6.QtCore import QMimeData, Qt, QTimer, QUrl
from PySide6.QtGui import QDrag, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QGridLayout,
    QAbstractItemView, QCheckBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMainWindow, QMessageBox, QProgressBar, QPushButton,
    QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QComboBox,
)

from .. import settings as settings_store
from ..data.tokens import Pattern
from ..drums.vocab import PIECES
from ..ableton.mcp_push import push_pattern, set_live_tempo
from ..ai.describe import describe, find_claude
from ..engine import Engine
from ..kit import default_kit, kit_from_dict, kit_to_dict
from ..export.midi_out import pattern_to_midi
from ..favorites import Favorites
from ..model.generate import NotTrained
from ..tap_tempo import TapTempo
from ..paths import app_support_dir
from .drum_spinner import DrumSpinner
from .pattern_grid import PatternGrid
from .theme import accent
from .stemulate_dialog import StemulateDialog
from .tab_editor import TabEditor
from ..audio.recorder import Recorder
from ..audio.riff import riff_strengths
from .workers import DescribeWorker, ListenWorker, TrainWorker

NONE_LABEL = "(none)"


def pattern_text(pattern: Pattern) -> str:
    lines = []
    for bit, name in enumerate(PIECES):
        row = ""
        for bar in pattern:
            row += "".join("x" if m & (1 << bit) else "·" for m in bar) + " "
        lines.append(f"{name:<11}{row}")
    return "\n".join(lines)


class DragHandle(QLabel):
    """Drag this onto an Ableton track to drop the current beat as a MIDI clip."""

    def __init__(self, window):
        super().__init__("⠿ Drag current beat into Ableton")
        self._w = window
        self.setAlignment(Qt.AlignCenter)
        self.setStyleSheet("border: 1px dashed #999; border-radius: 8px; padding: 8px; color: #555;")

    def mouseMoveEvent(self, e):
        if self._w.current is None or not (e.buttons() & Qt.LeftButton):
            return
        pattern, bpm = self._w.current
        path = pattern_to_midi(pattern, bpm, app_support_dir() / "drag" / "groovee-beat.mid", kit=self._w.current_kit())
        mime = QMimeData(); mime.setUrls([QUrl.fromLocalFile(str(path))])
        drag = QDrag(self); drag.setMimeData(mime); drag.exec(Qt.CopyAction)


class FavoritesList(QListWidget):
    def __init__(self, favorites: Favorites, kit_provider=lambda: None):
        super().__init__()
        self.favorites = favorites
        self.kit_provider = kit_provider
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)

    def mimeData(self, items):
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(self.favorites.midi_path(i.data(Qt.UserRole), kit=self.kit_provider()))) for i in items])
        return mime


PIECE_LABELS = {"kick": "Kick", "snare": "Snare", "hat_closed": "Hi-hat (closed)", "hat_open": "Hi-hat (open)",
                "crash": "Crash", "ride": "Ride", "tom": "Toms"}


class KitRow:
    def __init__(self):
        self.enabled = QCheckBox(); self.enabled.setChecked(True)
        self.pitch = QSpinBox(); self.pitch.setRange(-12, 12); self.pitch.setSuffix(" st")
        self.attack = QSpinBox(); self.attack.setRange(0, 50); self.attack.setSuffix(" ms")
        self.length = QSpinBox(); self.length.setRange(25, 300); self.length.setSuffix(" %"); self.length.setValue(100)
        self.level = QSpinBox(); self.level.setRange(1, 127); self.level.setValue(100)


class KitDialog(QDialog):
    """Choose which drums are used, and shape Groovee's built-in drum sounds."""

    def __init__(self, window: "MainWindow"):
        super().__init__(window)
        self.w = window
        self.setWindowTitle("Kit")
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("Tick the drums you want in the beats. Level is how hard each drum is hit, "
                             "so it also changes plugins in Ableton. Pitch, attack and length shape "
                             "Groovee's own sound only."))
        grid = QGridLayout(); lay.addLayout(grid)
        for c, head in enumerate(("Use", "Drum", "Level", "Pitch", "Attack", "Length")):
            grid.addWidget(QLabel(f"<b>{head}</b>"), 0, c)
        self.rows: dict[str, KitRow] = {}
        kit = kit_from_dict(window.engine.settings.kit)
        for r, (name, label) in enumerate(PIECE_LABELS.items(), start=1):
            row = KitRow(); self.rows[name] = row
            self._load(row, kit[name])
            for c, wdg in enumerate((row.enabled, QLabel(label), row.level, row.pitch, row.attack, row.length)):
                grid.addWidget(wdg, r, c)
            for sig in (row.enabled.toggled, row.level.valueChanged, row.pitch.valueChanged, row.attack.valueChanged, row.length.valueChanged):
                sig.connect(self._changed)
        self.reset_btn = QPushButton("Reset kit"); self.reset_btn.clicked.connect(self.reset)
        lay.addWidget(self.reset_btn)

    @staticmethod
    def _load(row: KitRow, p):
        row.enabled.setChecked(p.enabled); row.pitch.setValue(p.pitch)
        row.attack.setValue(p.attack_ms); row.length.setValue(round(p.decay * 100)); row.level.setValue(p.level)

    def _changed(self, *_):
        self.w.engine.settings.kit = {
            n: {"enabled": r.enabled.isChecked(), "pitch": r.pitch.value(),
                "attack_ms": r.attack.value(), "decay": r.length.value() / 100,
                "level": r.level.value()}
            for n, r in self.rows.items()}
        self.w.save_settings(); self.w.apply_kit()

    def reset(self):
        for r in self.rows.values():
            r.enabled.blockSignals(True)
            self._load(r, default_kit()["kick"])
            r.enabled.blockSignals(False)
        self._changed()


class SettingsDialog(QDialog):
    def __init__(self, window: "MainWindow"):
        super().__init__(window)
        self.w = window
        self.setWindowTitle("Groovee settings")
        self.resize(520, 420)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("<b>MIDI folders Groovee learns from</b>"))
        self.folders = QListWidget(); lay.addWidget(self.folders)
        row = QHBoxLayout()
        add = QPushButton("Add folder…"); rm = QPushButton("Remove selected")
        add.clicked.connect(lambda: window.add_library_folder(window.choose_folder()))
        rm.clicked.connect(lambda: self.folders.currentItem() and window.remove_library_folder(Path(self.folders.currentItem().text())))
        row.addWidget(add); row.addWidget(rm); lay.addLayout(row)
        lay.addWidget(QLabel("<b>Genre for each artist</b> (double-click to edit)"))
        self.table = QTableWidget(0, 2); self.table.setHorizontalHeaderLabels(["Artist", "Genre"])
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemChanged.connect(self._genre_edited)
        lay.addWidget(self.table)
        self.mcp_cb = QCheckBox("Advanced: show “Add as Ableton clip” (needs the AbletonMCP script in Live)")
        self.mcp_cb.setChecked(window.engine.settings.enable_ableton_mcp)
        self.mcp_cb.toggled.connect(window.set_mcp_enabled)
        lay.addWidget(self.mcp_cb)
        lay.addWidget(QLabel("<b>Guitar input</b> (for “Listen to my riff”)"))
        in_row = QHBoxLayout()
        self.input_combo = QComboBox(); self.input_combo.addItem("")
        for name in window.recorder.devices():
            self.input_combo.addItem(name)
        cur = window.engine.settings.input_device
        if cur and self.input_combo.findText(cur) < 0:
            self.input_combo.addItem(cur)
        self.input_combo.setCurrentText(cur)
        self.input_combo.setToolTip("Blank means the Mac's default input.")
        self.channel_spin = QSpinBox(); self.channel_spin.setRange(1, 32)
        self.channel_spin.setValue(window.engine.settings.input_channel + 1)
        in_row.addWidget(self.input_combo, 1); in_row.addWidget(QLabel("input")); in_row.addWidget(self.channel_spin)
        lay.addLayout(in_row)
        self.input_combo.currentTextChanged.connect(self._input_changed)
        self.channel_spin.valueChanged.connect(self._input_changed)
        retrain = QPushButton("Re-learn now"); retrain.clicked.connect(window.start_training)
        lay.addWidget(retrain)
        self.refresh()

    def _input_changed(self, *_):
        st = self.w.engine.settings
        st.input_device = self.input_combo.currentText()
        st.input_channel = self.channel_spin.value() - 1
        self.w.save_settings()

    def refresh(self):
        self.folders.clear()
        for p in self.w.engine.settings.library_paths:
            self.folders.addItem(str(p))
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for a in self.w.engine.artists():
            r = self.table.rowCount(); self.table.insertRow(r)
            item = QTableWidgetItem(a); item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(r, 0, item)
            self.table.setItem(r, 1, QTableWidgetItem(settings_store.genre_for(self.w.engine.settings, a)))
        self.table.blockSignals(False)

    def _genre_edited(self, item):
        if item.column() == 1:
            artist = self.table.item(item.row(), 0).text()
            self.w.engine.settings.artist_genres[artist] = item.text().strip() or "unknown"
            self.w.save_settings()


class MainWindow(QMainWindow):
    def __init__(self, engine: Engine, player, favorites: Favorites, midi_sender=None, mcp_push=push_pattern,
                 mcp_tempo=set_live_tempo, describer=describe, describe_available=None, recorder=None):
        super().__init__()
        self.recorder = recorder if recorder is not None else Recorder()
        self._listen_worker = None
        self.describer = describer
        self._describe_worker = None
        self._tab_editor = None
        self._tap = TapTempo()
        self._describe_available = (find_claude() is not None) if describe_available is None else describe_available
        self.engine, self.player, self.favorites, self.midi_sender = engine, player, favorites, midi_sender
        self.mcp_push = mcp_push
        self.mcp_tempo = mcp_tempo
        self._tempo_timer = QTimer(self); self._tempo_timer.setSingleShot(True); self._tempo_timer.setInterval(300)
        self._tempo_timer.timeout.connect(self._push_tempo_to_ableton)
        self._suggested: int | None = None
        self.current: tuple[Pattern, int] | None = None
        self._worker = None
        self._retrain_requested = False
        self._count = 0
        self.setWindowTitle("Groovee")
        s = engine.settings
        root = QWidget(); self.setCentralWidget(root)
        lay = QVBoxLayout(root)

        head = QHBoxLayout()
        title = QLabel("Groovee"); title.setObjectName("title"); head.addWidget(title); head.addStretch()
        self.stemulate_btn = accent(QPushButton("🎧 Song → MIDI"), "violet"); self.stemulate_btn.clicked.connect(self.open_stemulate)
        self.tab_editor_btn = accent(QPushButton("📝 Tab editor"), "teal"); self.tab_editor_btn.clicked.connect(self.open_tab_editor)
        self.settings_btn = accent(QPushButton("⚙ Settings"), "ghost"); self.settings_btn.clicked.connect(self.open_settings)
        head.addWidget(self.stemulate_btn); head.addWidget(self.tab_editor_btn); head.addWidget(self.settings_btn); lay.addLayout(head)

        desc_row = QHBoxLayout()
        self.describe_edit = QLineEdit(); self.describe_edit.setPlaceholderText(
            "Describe it: “fast and angry, like early D4, 2 bars, no ride”")
        self.describe_btn = accent(QPushButton("✨ Describe"), "violet")
        self.describe_edit.returnPressed.connect(self.describe_request)
        self.describe_btn.clicked.connect(self.describe_request)
        desc_row.addWidget(self.describe_edit, 1); desc_row.addWidget(self.describe_btn)
        lay.addLayout(desc_row)
        for wdg in (self.describe_edit, self.describe_btn):
            wdg.setVisible(self._describe_available)

        style_row = QHBoxLayout()
        self.style_combo = QComboBox(); self.blend_combo = QComboBox()
        style_row.addWidget(QLabel("Style:")); style_row.addWidget(self.style_combo, 2)
        style_row.addWidget(QLabel("blend with:")); style_row.addWidget(self.blend_combo, 2)
        lay.addLayout(style_row)

        tempo_row = QHBoxLayout()
        self.bpm_spin = QSpinBox(); self.bpm_spin.setRange(60, 260); self.bpm_spin.setValue(s.bpm)
        self.bars_combo = QComboBox(); self.bars_combo.addItems(["1", "2", "3", "4"])
        self.bars_combo.setCurrentText(str(min(4, max(1, s.bars))))
        tempo_row.addWidget(QLabel("Tempo:")); tempo_row.addWidget(self.bpm_spin); tempo_row.addWidget(QLabel("BPM"))
        self.tap_btn = accent(QPushButton("Tap"), "teal"); self.tap_btn.setToolTip("Tap along to a song to set the tempo.")
        self.tap_btn.clicked.connect(self._tap_clicked); tempo_row.addWidget(self.tap_btn)
        self.tempo_hint_btn = QPushButton(); self.tempo_hint_btn.hide()
        self.tempo_hint_btn.clicked.connect(lambda: self._suggested and self.bpm_spin.setValue(self._suggested))
        self.auto_tempo_cb = QCheckBox("Match style tempo"); self.auto_tempo_cb.setChecked(s.auto_tempo)
        self.auto_tempo_cb.toggled.connect(self._auto_tempo_toggled)
        tempo_row.addWidget(self.tempo_hint_btn); tempo_row.addWidget(self.auto_tempo_cb)
        tempo_row.addSpacing(20); tempo_row.addWidget(QLabel("Bars:")); tempo_row.addWidget(self.bars_combo); tempo_row.addStretch()
        lay.addLayout(tempo_row)

        cb_row = QHBoxLayout()
        self.fills_cb = QCheckBox("Allow fills"); self.toms_cb = QCheckBox("Allow tom rolls")
        self.hats_cb = QCheckBox("Open hats")
        self.tom_groove_cb = QCheckBox("Tom groove")
        self.tom_groove_cb.setToolTip("Toms play the driving pulse instead of the hats.")
        self.tom_groove_cb.setChecked(s.tom_groove)
        self.fills_cb.setChecked(s.allow_fills); self.toms_cb.setChecked(s.allow_toms); self.hats_cb.setChecked(s.allow_open_hats)
        for cb in (self.fills_cb, self.toms_cb, self.tom_groove_cb, self.hats_cb):
            cb_row.addWidget(cb)
        self.kit_btn = accent(QPushButton("🥁 Kit…"), "amber"); self.kit_btn.clicked.connect(self.open_kit)
        cb_row.addStretch(); cb_row.addWidget(self.kit_btn); lay.addLayout(cb_row)

        self.sound_cb = QCheckBox("Play sound in Groovee (untick to hear only Ableton)")
        self.sound_cb.setChecked(s.play_sound)
        self.sound_cb.toggled.connect(self._sound_toggled)
        lay.addWidget(self.sound_cb)

        self.generate_btn = QPushButton("▶  GENERATE"); self.generate_btn.setObjectName("generate")
        self.generate_btn.setEnabled(False); self.generate_btn.clicked.connect(self.generate)
        gen_row = QHBoxLayout(); gen_row.addWidget(self.generate_btn, 1)
        self.listen_btn = accent(QPushButton("🎸 Listen to my riff"), "pink")
        self.listen_btn.setObjectName("listen"); self.listen_btn.setMinimumHeight(self.generate_btn.sizeHint().height())
        self.listen_btn.setToolTip("Count in one bar, then play your riff into the audio interface. "
                                   "Groovee writes drums that lock to it. Uses the Bars and Tempo above.")
        self.listen_btn.setEnabled(False); self.listen_btn.clicked.connect(self.listen_to_riff)
        gen_row.addWidget(self.listen_btn)
        lay.addLayout(gen_row)

        self.busy_row = QWidget(); busy_lay = QHBoxLayout(self.busy_row); busy_lay.setContentsMargins(0, 0, 0, 0)
        self.spinner = DrumSpinner(72)
        busy_text = QVBoxLayout()
        self.busy_label = QLabel(""); self.busy_label.setObjectName("busy")
        self.progress_bar = QProgressBar(); self.progress_bar.setRange(0, 100); self.progress_bar.hide()
        busy_text.addWidget(self.busy_label); busy_text.addWidget(self.progress_bar)
        busy_lay.addWidget(self.spinner); busy_lay.addLayout(busy_text, 1)
        self.busy_row.hide(); lay.addWidget(self.busy_row)
        self._busy: dict[str, str] = {}
        self.pattern_grid = PatternGrid(); self.pattern_grid.changed.connect(self._pattern_edited)
        lay.addWidget(self.pattern_grid)
        hist = QHBoxLayout()
        self.undo_btn = accent(QPushButton("↶ Undo"), "ghost"); self.redo_btn = accent(QPushButton("↷ Redo"), "ghost")
        self.undo_btn.clicked.connect(self.pattern_grid.undo); self.redo_btn.clicked.connect(self.pattern_grid.redo)
        self.pattern_grid.history_changed.connect(self._refresh_history)
        hist.addStretch(); hist.addWidget(self.undo_btn); hist.addWidget(self.redo_btn); lay.addLayout(hist)
        QShortcut(QKeySequence.Undo, self, activated=lambda: self._undo_key(False))
        QShortcut(QKeySequence.Redo, self, activated=lambda: self._undo_key(True))
        self._refresh_history()

        act = QHBoxLayout()
        self.keep_btn = accent(QPushButton("♥ Keep"), "pink"); self.save_btn = accent(QPushButton("Save .mid…"), "teal")
        self.send_btn = accent(QPushButton("Send to Ableton"), "violet")
        self.push_btn = accent(QPushButton("Add as Ableton clip"), "amber"); self.push_btn.clicked.connect(self.push_clip)
        for b in (self.keep_btn, self.save_btn, self.send_btn, self.push_btn):
            b.setEnabled(False); act.addWidget(b)
        self.keep_btn.clicked.connect(self.keep); self.save_btn.clicked.connect(self.save_midi)
        self.send_btn.clicked.connect(self.send_to_ableton)
        lay.addLayout(act)
        lay.addWidget(DragHandle(self))

        lay.addWidget(QLabel("<b>Favorites</b> (drag one into Ableton)"))
        self.favorites_list = FavoritesList(favorites, self.current_kit); self.favorites_list.setMaximumHeight(110)
        self.favorites_list.itemDoubleClicked.connect(self.play_favorite)
        lay.addWidget(self.favorites_list)
        rm = QPushButton("Remove favorite"); rm.clicked.connect(self.remove_favorite); lay.addWidget(rm)

        self.status_label = QLabel(engine.message); self.status_label.setWordWrap(True)
        lay.addWidget(self.status_label)

        for w in (self.fills_cb, self.toms_cb, self.tom_groove_cb, self.hats_cb):
            w.toggled.connect(self._remember)
        self.bars_combo.currentTextChanged.connect(self._remember)
        self.bpm_spin.valueChanged.connect(self._bpm_changed)
        self.style_combo.currentTextChanged.connect(self._style_changed)
        self._reload_favorites()
        self._refresh_send_button()
        self.apply_kit(restart=False)

    # -- plumbing ------------------------------------------------------
    def say(self, text: str):
        self.status_label.setText(text)

    def save_settings(self):
        settings_store.save(self.engine.settings)

    def _remember(self):
        s = self.engine.settings
        s.allow_fills, s.allow_toms = self.fills_cb.isChecked(), self.toms_cb.isChecked()
        s.tom_groove = self.tom_groove_cb.isChecked()
        s.allow_open_hats, s.bars, s.bpm = self.hats_cb.isChecked(), int(self.bars_combo.currentText()), self.bpm_spin.value()
        self.save_settings()

    def _sound_toggled(self, on: bool):
        self.engine.settings.play_sound = on
        self.save_settings()
        if not on:
            self.player.stop()
        elif self.current is not None:
            self.player.start(*self.current)

    def _auto_tempo_toggled(self, on: bool):
        self.engine.settings.auto_tempo = on
        self.save_settings()
        self._style_changed(self.style_combo.currentText())

    def _style_changed(self, style: str):
        self._suggested = self.engine.suggested_bpm(style) if style else None
        if self._suggested and self.auto_tempo_cb.isChecked():
            self.bpm_spin.setValue(self._suggested)
        self._update_tempo_hint()

    def _tap_clicked(self):
        bpm = self._tap.tap()
        if bpm is None:
            self.say("Tap the Tap button along with the beat, a few times, to set the tempo.")
        else:
            self.bpm_spin.setValue(bpm)
            self.say(f"Tapped tempo: {bpm} BPM.")

    def _update_tempo_hint(self):
        sug = self._suggested
        show = bool(sug) and sug != self.bpm_spin.value()
        self.tempo_hint_btn.setVisible(show)
        if show:
            self.tempo_hint_btn.setText(f"Use {self.style_combo.currentText()} tempo: {sug} BPM")

    def _push_tempo_to_ableton(self):
        result = self.mcp_tempo(self.bpm_spin.value())
        if not result.ok:
            self.say(result.message)

    def _bpm_changed(self, _):
        self._remember()
        self._update_tempo_hint()
        if self.engine.settings.enable_ableton_mcp:
            self._tempo_timer.start()  # debounce: only the last value reaches Ableton
        if self.current is not None:
            self.current = (self.current[0], self.bpm_spin.value())
            if self.sound_cb.isChecked():
                self.player.start(*self.current)

    def _refresh_send_button(self):
        ok = bool(self.midi_sender and self.midi_sender.available())
        self.send_btn.setVisible(self.midi_sender is not None)
        self.send_btn.setEnabled(ok and self.current is not None)
        self.send_btn.setToolTip("" if ok else "MIDI isn't available on this Mac.")
        self.push_btn.setVisible(self.engine.settings.enable_ableton_mcp)
        self.push_btn.setEnabled(self.current is not None)

    # -- busy indicator ------------------------------------------------
    def _busy_on(self, reason: str, text: str, progress: bool = False):
        self._busy[reason] = text
        self.busy_label.setText(text)
        self.progress_bar.setVisible(progress or "train" in self._busy)
        self.busy_row.show(); self.spinner.start()

    def _busy_off(self, reason: str):
        self._busy.pop(reason, None)
        if self._busy:
            self.busy_label.setText(list(self._busy.values())[-1])
            self.progress_bar.setVisible("train" in self._busy)
        else:
            self.busy_row.hide(); self.spinner.stop(); self.progress_bar.hide()

    # -- library / training -------------------------------------------
    def choose_folder(self) -> Path | None:
        d = QFileDialog.getExistingDirectory(self, "Choose a folder of MIDI files")
        return Path(d) if d else None

    def start(self):
        if self.midi_sender is not None:
            self.midi_sender.open()  # make the "Groovee" port visible in Live right away
        if not self.engine.settings.library_paths:
            folder = self.choose_folder()
            if folder is None:
                self.say("Add a folder of MIDI files (⚙ Settings) to get started.")
                return
            self.engine.settings.library_paths.append(folder)
            self.save_settings()
        self.start_training()

    def start_training(self):
        if self._worker is not None and self._worker.isRunning():
            self._retrain_requested = True  # run again once the current pass finishes
            return
        self._retrain_requested = False
        self.generate_btn.setEnabled(False); self.listen_btn.setEnabled(False)
        self.say("Learning your drummers…")
        self.progress_bar.setValue(0); self._busy_on("train", "Learning your drummers…", progress=True)
        self._worker = TrainWorker(self.engine)
        self._worker.progress.connect(lambda f: self.progress_bar.setValue(int(f * 100)))
        self._worker.finished_ok.connect(self._training_done)
        self._worker.failed.connect(self._training_failed)
        self._worker.start()

    def _training_failed(self, message: str):
        self._busy_off("train")
        self.say(f"Something went wrong while learning: {message}")

    def _training_done(self):
        if self._retrain_requested:
            self._worker.wait()
            self.start_training()
            return
        self._busy_off("train")
        prev, prev_b = self.style_combo.currentText(), self.blend_combo.currentText()
        styles = self.engine.artists() + self.engine.genres()
        self.style_combo.clear(); self.style_combo.addItems(styles)
        self.blend_combo.clear(); self.blend_combo.addItems([NONE_LABEL] + styles)
        if prev in styles:
            self.style_combo.setCurrentText(prev)
        if prev_b in styles:
            self.blend_combo.setCurrentText(prev_b)
        warn = f" ({len(self.engine.warnings)} folder problem(s): {self.engine.warnings[0]})" if self.engine.warnings else ""
        self.say(self.engine.message + warn)
        self.generate_btn.setEnabled(self.engine.can_generate and bool(styles))
        self.listen_btn.setEnabled(self.generate_btn.isEnabled() and self._listen_worker is None)

    def add_library_folder(self, folder: Path | None):
        if folder is None or folder in self.engine.settings.library_paths:
            return
        self.engine.settings.library_paths.append(Path(folder))
        self.save_settings(); self.start_training()

    def remove_library_folder(self, folder: Path):
        paths = self.engine.settings.library_paths
        if folder in paths:
            paths.remove(folder)
        self.save_settings(); self.start_training()

    def set_mcp_enabled(self, on: bool):
        self.engine.settings.enable_ableton_mcp = on
        self.save_settings(); self._refresh_send_button()

    def current_kit(self):
        return kit_from_dict(self.engine.settings.kit)

    def apply_kit(self, restart: bool = True):
        self.player.set_kit(self.current_kit())
        if self.midi_sender is not None:
            self.midi_sender.set_kit(self.current_kit())
        if restart and self.current is not None and self.sound_cb.isChecked():
            self.player.start(*self.current)  # replay so the change is audible straight away

    def open_kit(self):
        KitDialog(self).exec()

    def open_stemulate(self):
        StemulateDialog(self).exec()

    def open_tab_editor(self):
        """Point-and-click drum tab editor, started from the current beat. One window at a time."""
        if self._tab_editor is not None and self._tab_editor.isVisible():
            self._tab_editor.raise_(); self._tab_editor.activateWindow()
            return
        bars, bpm = (list(self.current[0]), self.current[1]) if self.current else (None, self.bpm_spin.value())
        self._tab_editor = TabEditor(self.player, lambda: list(self.engine.settings.library_paths),
                                     self.start_training, bars=bars, bpm=bpm)
        self._tab_editor.show()

    def open_settings(self):
        dlg = SettingsDialog(self)
        dlg.exec()

    # -- describe (ask Claude to pick the settings) --------------------
    def describe_request(self):
        text = self.describe_edit.text().strip()
        if not text or self._describe_worker is not None:
            return
        styles = self.engine.artists() + self.engine.genres()
        self.describe_btn.setEnabled(False)
        self.say("Asking Claude…")
        self._busy_on("describe", "Asking Claude…")
        w = self._describe_worker = DescribeWorker(self.describer, text, styles, self)
        w.done.connect(self._describe_done); w.failed.connect(self._describe_failed)
        w.finished.connect(self._describe_finished)
        w.start()

    def _describe_finished(self):
        self._describe_worker = None
        self._busy_off("describe")
        self.describe_btn.setEnabled(True)

    def _describe_failed(self, message: str):
        self.say(message)

    def _describe_done(self, req):
        if req.style and self.style_combo.findText(req.style) >= 0:
            self.style_combo.setCurrentText(req.style)
        self.blend_combo.setCurrentText(req.blend if req.blend and self.blend_combo.findText(req.blend) >= 0 else NONE_LABEL)
        if req.bars:
            self.bars_combo.setCurrentText(str(req.bars))
        for cb, v in ((self.fills_cb, req.allow_fills), (self.toms_cb, req.allow_toms),
                       (self.tom_groove_cb, req.tom_groove), (self.hats_cb, req.allow_open_hats)):
            if v is not None:
                cb.setChecked(v)
        if req.bpm:
            self.bpm_spin.setValue(req.bpm)  # after style, which may auto-set the tempo
        kit = kit_to_dict(self.current_kit())
        for name in kit:
            kit[name]["enabled"] = name not in req.drums_off
        self.engine.settings.kit = kit
        self.save_settings(); self.apply_kit(restart=False)
        self.generate()
        if req.drums_off:
            self.say(self.status_label.text() + " Drums off: " + ", ".join(req.drums_off) + " (see Kit…).")

    # -- generating ----------------------------------------------------
    def _options(self):
        style = self.style_combo.currentText() or None
        blend = self.blend_combo.currentText()
        return self.engine.make_options(
            style, None if blend in ("", NONE_LABEL) else blend, bars=int(self.bars_combo.currentText()),
            allow_fills=self.fills_cb.isChecked(), allow_toms=self.toms_cb.isChecked(),
            allow_open_hats=self.hats_cb.isChecked(), tom_groove=self.tom_groove_cb.isChecked())

    def generate(self):
        try:
            result = self.engine.generate(self._options())
        except NotTrained:
            self.say("Still learning your drummers. Try again in a moment.")
            return
        self._present(result)

    def _present(self, result, riff=None, prefix: str = ""):
        bpm = self.bpm_spin.value()
        self.current = (result.pattern, bpm)
        self.pattern_grid.set_pattern(result.pattern)
        self.pattern_grid.set_riff(riff)
        for b in (self.keep_btn, self.save_btn):
            b.setEnabled(True)
        note = " ".join(result.notes)
        if not self.sound_cb.isChecked():
            self.say((prefix + "Groovee sound is off; listen in Ableton. " + note).strip())
        elif self.player.start(result.pattern, bpm):
            self.say((prefix + "Playing. " + note).strip())
        else:
            self.say(prefix + "No audio output found, but you can still save the beat as a .mid. " + note)
        if self.midi_sender is not None and self.midi_sender.active:
            self.midi_sender.send_loop(result.pattern, bpm)
        self._refresh_send_button()

    # -- listen to a guitar riff ---------------------------------------
    def listen_to_riff(self):
        if self._listen_worker is not None or not self.engine.can_generate:
            return
        st = self.engine.settings
        self.player.stop()  # so the drums don't bleed into the take
        self.listen_btn.setEnabled(False)
        bars = int(self.bars_combo.currentText())
        self.say("Get ready: one bar of clicks, then play your riff.")
        self._busy_on("listen", "Listening…")
        w = self._listen_worker = ListenWorker(self.recorder, self.bpm_spin.value(), bars,
                                               st.input_device, st.input_channel, self)
        w.done.connect(self._listen_done); w.failed.connect(self._listen_failed)
        w.finished.connect(self._listen_finished)
        w.start()

    def _listen_finished(self):
        self._listen_worker = None
        self._busy_off("listen")
        self.listen_btn.setEnabled(self.engine.can_generate)

    def _listen_failed(self, message: str):
        self.say(message)

    def _listen_done(self, onsets, start_s: float):
        bars = int(self.bars_combo.currentText())
        riff = riff_strengths(onsets, self.bpm_spin.value(), bars, start=start_s)
        if sum(1 for v in riff if v > 0) < 2:
            self.say("Didn't hear a riff. Check the input in Settings, turn the guitar up, and try again.")
            return
        try:
            result = self.engine.generate_for_riff(self._options(), riff)
        except NotTrained:
            self.say("Still learning your drummers. Try again in a moment.")
            return
        heard = sum(1 for v in riff if v > 0)
        self._present(result, riff, prefix=f"Heard {heard} notes. ")

    def _undo_key(self, redo: bool):
        """⌘Z undoes typing while the Describe box has focus, otherwise it undoes a pattern edit."""
        focus = QApplication.focusWidget()
        if isinstance(focus, QLineEdit):
            (focus.redo if redo else focus.undo)()
        else:
            (self.pattern_grid.redo if redo else self.pattern_grid.undo)()

    def _refresh_history(self):
        self.undo_btn.setEnabled(self.pattern_grid.can_undo())
        self.redo_btn.setEnabled(self.pattern_grid.can_redo())

    def _pattern_edited(self, pattern):
        if self.current is None:
            return
        self.current = (pattern, self.current[1])
        if self.sound_cb.isChecked():
            self.player.start(*self.current)
        if self.midi_sender is not None and self.midi_sender.active:
            self.midi_sender.send_loop(*self.current)

    # -- keep / save / send -------------------------------------------
    def keep(self):
        if self.current is None:
            return
        self._count += 1
        style = self.style_combo.currentText()
        self.favorites.add(self.current[0], self.current[1], f"{style} {self._count}", style)
        self._reload_favorites()

    def _reload_favorites(self):
        self.favorites_list.clear()
        for f in self.favorites.list():
            it = QListWidgetItem(f"{f.label} · {f.bpm} BPM"); it.setData(Qt.UserRole, f.id)
            self.favorites_list.addItem(it)

    def remove_favorite(self):
        it = self.favorites_list.currentItem()
        if it:
            self.favorites.remove(it.data(Qt.UserRole)); self._reload_favorites()

    def play_favorite(self, item):
        fav = next((f for f in self.favorites.list() if f.id == item.data(Qt.UserRole)), None)
        if fav:
            self.current = (fav.pattern, fav.bpm)
            self.pattern_grid.set_pattern(fav.pattern)
            if self.sound_cb.isChecked():
                self.player.start(fav.pattern, fav.bpm)

    def ask_save_path(self) -> Path | None:
        p, _ = QFileDialog.getSaveFileName(self, "Save beat", "groovee-beat.mid", "MIDI (*.mid)")
        return Path(p) if p else None

    def save_midi(self):
        if self.current is None:
            return
        path = self.ask_save_path()
        if path:
            pattern_to_midi(self.current[0], self.current[1], path, kit=self.current_kit())
            self.say(f"Saved {path.name}.")

    def send_to_ableton(self):
        if self.current is None or self.midi_sender is None:
            return
        if self.midi_sender.open() and self.midi_sender.send_loop(*self.current):
            self.say("Sending to Ableton. Arm a drum track listening to the “Groovee” MIDI input.")
        else:
            self.say("Couldn't open a MIDI port for Ableton.")

    def push_clip(self):
        if self.current is None:
            return
        self.say(self.mcp_push(*self.current, kit=self.current_kit()).message)

    def closeEvent(self, e):
        self._retrain_requested = False
        if self._worker is not None and self._worker.isRunning():
            if not self._worker.wait(30000):
                self._worker.terminate(); self._worker.wait()
        if self._tab_editor is not None:
            self._tab_editor.close()
        lw = self._listen_worker
        if lw is not None and lw.isRunning() and not lw.wait(15000):
            lw.terminate(); lw.wait()
        dw = self._describe_worker
        if dw is not None and dw.isRunning() and not dw.wait(2000):
            dw.terminate(); dw.wait()
        self.player.stop()
        if self.midi_sender:
            self.midi_sender.stop()
        super().closeEvent(e)
