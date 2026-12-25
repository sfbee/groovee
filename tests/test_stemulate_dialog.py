from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from groovee.app.main_window import MainWindow
from groovee.app.stemulate_dialog import StemulateDialog
from groovee.engine import Engine
from groovee.favorites import Favorites
from groovee.settings import Settings
from test_ui import FakePlayer


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path / "home"))


def make(qtbot, tmp_path, libraries=True, found=None, launched=None, **settings):
    lib = tmp_path / "lib"; lib.mkdir()
    eng = Engine(Settings(library_paths=[lib] if libraries else [], **settings))
    w = MainWindow(eng, FakePlayer(), Favorites(), describe_available=False)
    qtbot.addWidget(w)
    launched = launched if launched is not None else []
    d = StemulateDialog(w, finder=lambda chosen: found, launcher=lambda app: launched.append(app) or True)
    qtbot.addWidget(d)
    return w, d, lib, launched


def test_without_a_library_folder_it_explains_and_disables_the_steps(qtbot, tmp_path):
    _, d, _, _ = make(qtbot, tmp_path, libraries=False)
    assert "library folder" in d.status_label.text().lower()
    assert not d.open_btn.isEnabled() and not d.copy_btn.isEnabled()


def test_copy_path_creates_the_artist_folder_and_copies_it(qtbot, tmp_path):
    _, d, lib, _ = make(qtbot, tmp_path)
    d.artist_edit.setText("My Band")
    d.copy_btn.click()
    assert (lib / "My Band").is_dir()
    assert QApplication.clipboard().text() == str(lib / "My Band")
    assert "paste" in d.status_label.text().lower()


def test_open_stemulate_launches_the_found_app_and_tells_what_to_do_next(qtbot, tmp_path):
    app = tmp_path / "Stemulate.app"; app.mkdir()
    _, d, lib, launched = make(qtbot, tmp_path, found=app)
    d.artist_edit.setText("My Band")
    d.open_btn.click()
    assert launched == [app] and (lib / "My Band").is_dir()
    text = d.status_label.text()
    assert "Groovee folder" in text and str(lib / "My Band") in text


def test_open_stemulate_when_it_is_not_installed_shows_install_help(qtbot, tmp_path):
    _, d, _, launched = make(qtbot, tmp_path, found=None)
    d.artist_edit.setText("My Band")
    d.open_btn.click()
    assert launched == []
    assert "isn't installed" in d.status_label.text() and not d.find_btn.isHidden()
    assert "uv python install 3.10" in d.install_text.toPlainText()


def test_unsafe_artist_names_are_refused_before_anything_is_created(qtbot, tmp_path):
    app = tmp_path / "Stemulate.app"; app.mkdir()
    _, d, lib, launched = make(qtbot, tmp_path, found=app)
    for bad in ("", "../up", "a/b"):
        d.artist_edit.setText(bad)
        d.open_btn.click(); d.copy_btn.click()
    assert launched == [] and not list(lib.iterdir())
    assert "name" in d.status_label.text().lower()


def test_tempo_starts_from_the_main_window_and_follows_a_known_artists_tempo(qtbot, tmp_path):
    w, d, _, _ = make(qtbot, tmp_path)
    assert d.tempo_spin.value() == w.bpm_spin.value()
    w.engine.suggested_bpm = lambda style: 170 if style == "Dillinger Four" else None
    d.artist_edit.setText("Dillinger Four")
    assert d.tempo_spin.value() == 170
    d.artist_edit.setText("Nobody")
    assert d.tempo_spin.value() == 170  # unknown artist: keep what is there


def test_tap_tempo_sets_the_tempo(qtbot, tmp_path):
    from groovee.tap_tempo import TapTempo

    class Clock:
        now = 0.0
        def __call__(self): return self.now
    _, d, _, _ = make(qtbot, tmp_path)
    clock = Clock(); d._tap = TapTempo(clock)
    for t in (0.0, 0.4, 0.8):
        clock.now = t; d.tap_btn.click()
    assert d.tempo_spin.value() == 150


def test_find_stemulate_remembers_the_chosen_app(qtbot, tmp_path):
    w, d, _, _ = make(qtbot, tmp_path)
    chosen = tmp_path / "Elsewhere" / "Stemulate.app"; chosen.mkdir(parents=True)
    d.ask_app = lambda: chosen
    d.find_btn.click()
    assert w.engine.settings.stemulate_app == str(chosen)


def test_done_button_asks_groovee_to_learn_the_new_files(qtbot, tmp_path):
    w, d, _, _ = make(qtbot, tmp_path)
    calls = []
    w.start_training = lambda: calls.append(1)
    d.update_btn.click()
    assert calls == [1]


def test_main_window_button_opens_the_dialog(qtbot, tmp_path, monkeypatch):
    w, _, _, _ = make(qtbot, tmp_path)
    opened = []
    monkeypatch.setattr("groovee.app.main_window.StemulateDialog",
                        lambda win: type("D", (), {"exec": lambda self: opened.append(win)})())
    w.stemulate_btn.click()
    assert opened == [w]
