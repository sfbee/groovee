from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
    QSpinBox, QVBoxLayout,
)

from ..stemulate_link import artist_folder, find_stemulate, launch
from ..tap_tempo import TapTempo
from .theme import accent

INTRO = ("<b>Make MIDI drums from a song you own.</b><br>"
         "Stemulate listens to a song file and writes out its drum part as MIDI, and Groovee learns from it. "
         "Use recordings you own.")
STEPS = ("<ol>"
         "<li>Type the artist's name. Groovee makes a folder for them.</li>"
         "<li>Set the song's tempo. Stemulate needs it. Tap along to the song if you don't know it.</li>"
         "<li><b>Open Stemulate.</b> Choose the song's audio file, tick <b>Drums</b>, enter the tempo, "
         "paste the folder into <b>Groovee folder</b>, and press <b>Transcribe</b>.</li>"
         "<li>When Stemulate finishes, press <b>Done: learn from it</b>.</li></ol>")
LIMITS = ("Stemulate works the drums out from the audio, and only hears kick, snare and closed hi-hat, so expect "
          "some mistakes. Give it the right tempo and a song that starts on the first beat, or the rhythm will be "
          "smeared. Clean 4/4 recordings with clear drums work best. Groovee only learns from the bars that sound "
          "like a driving groove, so it skips the rest.")
INSTALL = """\
brew install ffmpeg libsndfile uv
uv python install 3.10
cd path/to/groovee/third_party/stemulate
PYTHON="$(uv python find 3.10)" ./scripts/install-macos.sh
.venv/bin/stemulate"""


class StemulateDialog(QDialog):
    """Walks a user through turning a song they own into drum MIDI in their Groovee library, using Stemulate."""

    def __init__(self, window, finder=find_stemulate, launcher=launch):
        super().__init__(window)
        self.w, self._finder, self._launcher = window, finder, launcher
        self._tap = TapTempo()
        self.setWindowTitle("Song → MIDI")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        intro = QLabel(INTRO); intro.setWordWrap(True); lay.addWidget(intro)
        steps = QLabel(STEPS); steps.setWordWrap(True); lay.addWidget(steps)

        roots = [Path(p) for p in window.engine.settings.library_paths]
        self.root_combo = QComboBox(); self.root_combo.addItems([str(r) for r in roots])
        self.root_combo.setVisible(len(roots) > 1)
        lay.addWidget(self.root_combo)

        row = QHBoxLayout()
        self.artist_edit = QLineEdit(); self.artist_edit.setPlaceholderText("Artist or band name")
        row.addWidget(QLabel("Artist:")); row.addWidget(self.artist_edit, 1)
        self.tempo_spin = QSpinBox(); self.tempo_spin.setRange(60, 260); self.tempo_spin.setValue(window.bpm_spin.value())
        self.tap_btn = accent(QPushButton("Tap"), "teal")
        row.addWidget(QLabel("Tempo:")); row.addWidget(self.tempo_spin); row.addWidget(QLabel("BPM")); row.addWidget(self.tap_btn)
        lay.addLayout(row)

        btns = QHBoxLayout()
        self.open_btn = accent(QPushButton("Open Stemulate"), "teal")
        self.copy_btn = accent(QPushButton("Copy folder path"), "ghost")
        self.find_btn = accent(QPushButton("Find Stemulate…"), "ghost"); self.find_btn.hide()
        for b in (self.open_btn, self.copy_btn, self.find_btn):
            btns.addWidget(b)
        btns.addStretch(); lay.addLayout(btns)

        self.install_text = QPlainTextEdit(INSTALL); self.install_text.setReadOnly(True)
        self.install_text.setMaximumHeight(96); self.install_text.hide(); lay.addWidget(self.install_text)
        self.status_label = QLabel(""); self.status_label.setWordWrap(True)
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.status_label)
        limits = QLabel(LIMITS); limits.setWordWrap(True); lay.addWidget(limits)
        self.update_btn = accent(QPushButton("Done: learn from it"), "amber"); lay.addWidget(self.update_btn)

        self.tap_btn.clicked.connect(self._tapped)
        self.open_btn.clicked.connect(self.open_stemulate)
        self.copy_btn.clicked.connect(self.copy_path)
        self.find_btn.clicked.connect(self.choose_app)
        self.update_btn.clicked.connect(self.learn)
        self.artist_edit.textChanged.connect(self._artist_changed)
        if not roots:
            for b in (self.open_btn, self.copy_btn, self.update_btn):
                b.setEnabled(False)
            self.status_label.setText("Add a library folder in Settings first. Stemulate's drums are saved into it.")

    # -- helpers -------------------------------------------------------
    def _artist_changed(self, text: str):
        bpm = self.w.engine.suggested_bpm(text.strip())
        if bpm:
            self.tempo_spin.setValue(bpm)

    def _tapped(self):
        bpm = self._tap.tap()
        if bpm is None:
            self.status_label.setText("Tap along with the song a few times to find its tempo.")
        else:
            self.tempo_spin.setValue(bpm)
            self.status_label.setText(f"Tapped tempo: {bpm} BPM.")

    def _folder(self) -> Path | None:
        """The artist's folder inside the library, created now so Stemulate's folder picker can find it."""
        try:
            return artist_folder(Path(self.root_combo.currentText() or self.w.engine.settings.library_paths[0]),
                                 self.artist_edit.text())
        except ValueError as e:
            self.status_label.setText(str(e))
            return None

    # -- actions -------------------------------------------------------
    def copy_path(self):
        folder = self._folder()
        if folder:
            QApplication.clipboard().setText(str(folder))
            self.status_label.setText("Copied. Paste it into Stemulate's “Groovee folder” box.")

    def open_stemulate(self):
        folder = self._folder()
        if not folder:
            return
        app = self._finder(self.w.engine.settings.stemulate_app)
        if app is None:
            self.install_text.show(); self.find_btn.show()
            self.status_label.setText("Stemulate isn't installed. Install it with the steps below, or press "
                                      "Find Stemulate… if it's somewhere unusual.")
            return
        if not self._launcher(app):
            self.status_label.setText("Couldn't open Stemulate. Try opening it from your Applications folder.")
            return
        QApplication.clipboard().setText(str(folder))
        self.status_label.setText(
            f"Stemulate is opening. In it: choose your song, tick Drums, set the tempo to {self.tempo_spin.value()}, "
            f"and put this in “Groovee folder” (it's already copied):\n{folder}")

    def ask_app(self) -> Path | None:
        p, _ = QFileDialog.getOpenFileName(self, "Find Stemulate", "/Applications", "Applications (*.app)")
        return Path(p) if p else None

    def choose_app(self):
        app = self.ask_app()
        if app:
            self.w.engine.settings.stemulate_app = str(app)
            self.w.save_settings()
            self.status_label.setText(f"Using {app.name}. Press Open Stemulate.")

    def learn(self):
        self.w.start_training()
        self.accept()
