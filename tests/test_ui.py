from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from groovee.app.main_window import MainWindow, pattern_text
from groovee.engine import Engine
from groovee.favorites import Favorites
from groovee.model.generate import GenerationResult
from groovee.settings import Settings
from conftest import make_midi

K, S, H = 36, 38, 42
GROOVE = [(0, K), (0, H), (2, H), (4, S), (4, H), (6, H), (8, K), (8, H), (10, H), (12, S), (12, H), (14, H)]
FAST = dict(device="cpu", max_epochs=2, d_model=32, n_layers=2, n_heads=2)


class FakePlayer:
    def __init__(self, ok=True):
        self.ok, self.calls = ok, []

    def start(self, pattern, bpm):
        self.calls.append((pattern, bpm)); return self.ok

    def stop(self):
        self.calls.append("stop")

    def set_kit(self, kit):
        self.kit = kit


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path / "home"))


def library(tmp_path):
    d = tmp_path / "lib" / "A"; d.mkdir(parents=True)
    for i in range(3):
        make_midi(d / f"s{i}.mid", [GROOVE] * 4)
    return tmp_path / "lib"


def ready_window(qtbot, tmp_path, player=None, settings=None):
    s = settings or Settings(library_paths=[library(tmp_path)])
    eng = Engine(s, train_kwargs=FAST)
    w = MainWindow(eng, player or FakePlayer(), Favorites())
    qtbot.addWidget(w)
    w.start()
    qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    return w, eng


def test_generate_button_disabled_while_training_with_message(qtbot, tmp_path):
    eng = Engine(Settings(library_paths=[library(tmp_path)]), train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites()); qtbot.addWidget(w)
    w.start()
    assert not w.generate_btn.isEnabled() and "learning" in w.status_label.text().lower()
    qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    assert w.style_combo.count() >= 1


def test_click_generate_starts_player_with_pattern(qtbot, tmp_path):
    player = FakePlayer()
    w, eng = ready_window(qtbot, tmp_path, player)
    w.generate_btn.click()
    pattern, bpm = player.calls[-1]
    assert len(pattern) == 1 and len(pattern[0]) == 16 and bpm == w.bpm_spin.value()


def test_unchecked_boxes_pass_false_options_to_engine(qtbot, tmp_path, monkeypatch):
    w, eng = ready_window(qtbot, tmp_path)
    seen = []
    real = eng.generate
    monkeypatch.setattr(eng, "generate", lambda o: seen.append(o) or real(o))
    w.fills_cb.setChecked(False); w.toms_cb.setChecked(False)
    w.generate_btn.click()
    assert seen[0].allow_fills is False and seen[0].allow_toms is False
    w.toms_cb.setChecked(True); w.generate_btn.click()
    assert seen[-1].allow_toms is True


def test_no_audio_device_shows_message_and_enables_save(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path, FakePlayer(ok=False))
    w.generate_btn.click()
    assert "audio" in w.status_label.text().lower()
    assert w.save_btn.isEnabled()


def test_save_disabled_before_first_generate(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    assert not w.save_btn.isEnabled() and not w.keep_btn.isEnabled()


def test_first_run_prompts_for_folder_when_no_library(qtbot, tmp_path, monkeypatch):
    eng = Engine(Settings(), train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites()); qtbot.addWidget(w)
    asked = []
    monkeypatch.setattr(w, "choose_folder", lambda: asked.append(1) or None)
    w.start()
    assert asked and "folder" in w.status_label.text().lower()
    assert not w.generate_btn.isEnabled()


def test_add_and_remove_library_folder_persists(qtbot, tmp_path):
    from groovee import settings as st
    w, eng = ready_window(qtbot, tmp_path)
    extra = tmp_path / "extra"; extra.mkdir()
    w.add_library_folder(extra)
    assert extra in st.load().library_paths
    w.remove_library_folder(extra)
    assert extra not in st.load().library_paths


def test_keep_adds_favorite(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    w.generate_btn.click(); w.keep_btn.click()
    assert len(Favorites().list()) == 1 and w.favorites_list.count() == 1


def test_pattern_text_shows_each_piece():
    p = (tuple([1] + [0] * 15),)
    txt = pattern_text(p)
    assert "kick" in txt and txt.count("\n") >= 6


class FakeSender:
    def __init__(self):
        self.opened, self.sent, self.active = 0, [], False

    kit = None
    def set_kit(self, kit): self.kit = kit
    def available(self): return True
    def open(self): self.opened += 1; return True
    def send_loop(self, pattern, bpm): self.sent.append((pattern, bpm)); self.active = True; return True
    def stop(self): self.active = False


def test_send_to_ableton_opens_port_and_streams_current_beat_then_follows_new_beats(qtbot, tmp_path):
    s = Settings(library_paths=[library(tmp_path)])
    eng = Engine(s, train_kwargs=FAST)
    sender = FakeSender()
    w = MainWindow(eng, FakePlayer(), Favorites(), midi_sender=sender); qtbot.addWidget(w)
    w.start(); qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    w.generate_btn.click()
    assert w.send_btn.isEnabled()
    w.send_btn.click()
    assert sender.opened >= 1 and len(sender.sent) == 1
    w.generate_btn.click()
    assert len(sender.sent) == 2  # a new beat replaces the old one in Ableton too


def test_send_button_hidden_without_sender(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    assert not w.send_btn.isVisibleTo(w)


def test_push_button_hidden_unless_mcp_enabled(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    assert not w.push_btn.isVisibleTo(w)


def test_push_button_sends_current_beat_when_enabled(qtbot, tmp_path):
    from groovee.ableton.mcp_push import PushResult
    s = Settings(library_paths=[library(tmp_path)], enable_ableton_mcp=True)
    calls = []
    eng = Engine(s, train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites(), mcp_push=lambda p, b, kit=None: calls.append((p, b)) or PushResult(True, "Added a clip."))
    qtbot.addWidget(w); w.start(); qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    assert w.push_btn.isVisibleTo(w) and not w.push_btn.isEnabled()
    w.generate_btn.click()
    w.push_btn.click()
    assert len(calls) == 1 and calls[0][1] == w.bpm_spin.value() and "clip" in w.status_label.text().lower()


def test_push_failure_message_shown(qtbot, tmp_path):
    from groovee.ableton.mcp_push import PushResult
    s = Settings(library_paths=[library(tmp_path)], enable_ableton_mcp=True)
    eng = Engine(s, train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites(), mcp_push=lambda p, b, kit=None: PushResult(False, "Couldn't reach Ableton."))
    qtbot.addWidget(w); w.start(); qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    w.generate_btn.click(); w.push_btn.click()
    assert "reach ableton" in w.status_label.text().lower()


def test_generate_before_ready_shows_message_not_exception(qtbot, tmp_path):
    eng = Engine(Settings(library_paths=[library(tmp_path)]), train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites()); qtbot.addWidget(w)
    w.generate()  # engine never trained
    assert "learning" in w.status_label.text().lower()


def test_folder_added_during_training_is_not_lost(qtbot, tmp_path):
    eng = Engine(Settings(library_paths=[library(tmp_path)]), train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites()); qtbot.addWidget(w)
    w.start()  # training in progress
    second = tmp_path / "lib2" / "B"; second.mkdir(parents=True)
    for i in range(3):
        make_midi(second / f"s{i}.mid", [GROOVE] * 4)
    w.add_library_folder(tmp_path / "lib2")
    qtbot.waitUntil(lambda: w.generate_btn.isEnabled() and "B" in eng.artists(), timeout=60000)
    assert set(eng.artists()) == {"A", "B"}


def test_closing_window_during_training_does_not_crash(qtbot, tmp_path):
    eng = Engine(Settings(library_paths=[library(tmp_path)]), train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites()); qtbot.addWidget(w)
    w.start(); w.close()
    assert not w._worker.isRunning()


def sender_window(qtbot, tmp_path, player):
    s = Settings(library_paths=[library(tmp_path)])
    eng = Engine(s, train_kwargs=FAST)
    sender = FakeSender()
    w = MainWindow(eng, player, Favorites(), midi_sender=sender); qtbot.addWidget(w)
    w.start(); qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    return w, sender


def test_midi_port_is_opened_at_launch(qtbot, tmp_path):
    w, sender = sender_window(qtbot, tmp_path, FakePlayer())
    assert sender.opened >= 1


def test_unchecking_sound_stops_groovee_audio_and_generate_stays_silent(qtbot, tmp_path):
    player = FakePlayer()
    w, _ = sender_window(qtbot, tmp_path, player)
    w.generate_btn.click()
    assert player.calls[-1] != "stop" and len(player.calls) == 1
    w.sound_cb.setChecked(False)
    assert player.calls[-1] == "stop"
    n = len(player.calls)
    w.generate_btn.click()
    assert len(player.calls) == n and w.save_btn.isEnabled()
    assert "ableton" in w.status_label.text().lower()


def test_muted_generate_still_feeds_ableton(qtbot, tmp_path):
    w, sender = sender_window(qtbot, tmp_path, FakePlayer())
    w.generate_btn.click(); w.send_btn.click()
    w.sound_cb.setChecked(False)
    before = len(sender.sent)
    w.generate_btn.click()
    assert len(sender.sent) == before + 1


def test_rechecking_sound_resumes_current_beat(qtbot, tmp_path):
    player = FakePlayer()
    w, _ = sender_window(qtbot, tmp_path, player)
    w.generate_btn.click(); w.sound_cb.setChecked(False); w.sound_cb.setChecked(True)
    assert player.calls[-1][1] == w.bpm_spin.value()


def test_sound_choice_persists(qtbot, tmp_path):
    from groovee import settings as st
    w, _ = sender_window(qtbot, tmp_path, FakePlayer())
    w.sound_cb.setChecked(False)
    assert st.load().play_sound is False


def test_bars_choice_one_to_four_generates_that_many_bars(qtbot, tmp_path):
    player = FakePlayer()
    w, _ = ready_window(qtbot, tmp_path, player)
    assert [w.bars_combo.itemText(i) for i in range(w.bars_combo.count())] == ["1", "2", "3", "4"]
    for n in (1, 2, 3, 4):
        w.bars_combo.setCurrentText(str(n)); w.generate_btn.click()
        assert len(player.calls[-1][0]) == n
    from groovee import settings as st
    assert st.load().bars == 4


def tempo_window(qtbot, tmp_path, **settings_kw):
    root = tmp_path / "tempos"
    for artist, bpms in (("Fast", (200, 204, 196)), ("Slow", (140, 150, 145))):
        d = root / artist; d.mkdir(parents=True)
        for i, b in enumerate(bpms):
            make_midi(d / f"s{i}.mid", [GROOVE] * 4, bpm=b)
    calls = []
    s = Settings(library_paths=[root], **settings_kw)
    eng = Engine(s, train_kwargs=FAST)
    from groovee.ableton.mcp_push import PushResult
    w = MainWindow(eng, FakePlayer(), Favorites(), mcp_tempo=lambda b: calls.append(b) or PushResult(True, "ok"))
    qtbot.addWidget(w); w.start()
    qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    return w, calls


def test_changing_style_sets_suggested_tempo_when_auto_on(qtbot, tmp_path):
    w, _ = tempo_window(qtbot, tmp_path)
    w.style_combo.setCurrentText("Slow");  assert w.bpm_spin.value() == 145
    w.style_combo.setCurrentText("Fast");  assert w.bpm_spin.value() == 200


def test_auto_off_keeps_tempo_but_offers_button(qtbot, tmp_path):
    w, _ = tempo_window(qtbot, tmp_path, auto_tempo=False, bpm=170)
    w.style_combo.setCurrentText("Slow")
    assert w.bpm_spin.value() == 170
    assert w.tempo_hint_btn.isVisibleTo(w) and "145" in w.tempo_hint_btn.text()
    w.tempo_hint_btn.click()
    assert w.bpm_spin.value() == 145 and not w.tempo_hint_btn.isVisibleTo(w)


def test_unchecking_auto_tempo_persists(qtbot, tmp_path):
    from groovee import settings as st
    w, _ = tempo_window(qtbot, tmp_path)
    w.auto_tempo_cb.setChecked(False)
    assert st.load().auto_tempo is False


def test_bpm_change_sets_ableton_tempo_when_mcp_enabled(qtbot, tmp_path):
    w, calls = tempo_window(qtbot, tmp_path, enable_ableton_mcp=True, auto_tempo=False)
    w.bpm_spin.setValue(133)
    qtbot.waitUntil(lambda: 133 in calls, timeout=3000)


def test_bpm_change_does_not_touch_ableton_when_mcp_disabled(qtbot, tmp_path):
    w, calls = tempo_window(qtbot, tmp_path, auto_tempo=False)
    w.bpm_spin.setValue(133)
    qtbot.wait(700)
    assert calls == []


def kit_dialog(w):
    from groovee.app.main_window import KitDialog
    d = KitDialog(w)
    return d


def test_kit_dialog_has_a_row_for_every_piece(qtbot, tmp_path):
    from groovee.drums.vocab import PIECES
    w, _ = ready_window(qtbot, tmp_path)
    d = kit_dialog(w); qtbot.addWidget(d)
    assert list(d.rows) == list(PIECES)
    assert all(r.enabled.isChecked() and r.pitch.value() == 0 and r.attack.value() == 0 and r.length.value() == 100
               for r in d.rows.values())


def test_unticking_a_piece_saves_and_removes_it_from_beats(qtbot, tmp_path):
    from groovee import settings as st
    player = FakePlayer()
    w, _ = ready_window(qtbot, tmp_path, player)
    d = kit_dialog(w); qtbot.addWidget(d)
    d.rows["crash"].enabled.setChecked(False); d.rows["hat_open"].enabled.setChecked(False)
    assert st.load().kit["crash"]["enabled"] is False
    for _ in range(15):
        w.generate_btn.click()
        assert all(not (m & ((1 << 4) | (1 << 3))) for b in player.calls[-1][0] for m in b)


def test_sound_controls_reach_player_and_restart_current_beat(qtbot, tmp_path):
    player = FakePlayer()
    w, _ = ready_window(qtbot, tmp_path, player)
    w.generate_btn.click(); n = len(player.calls)
    d = kit_dialog(w); qtbot.addWidget(d)
    d.rows["kick"].pitch.setValue(-7); d.rows["snare"].attack.setValue(12); d.rows["snare"].length.setValue(150)
    assert player.kit["kick"].pitch == -7 and player.kit["snare"].attack_ms == 12 and player.kit["snare"].decay == 1.5
    assert len(player.calls) > n and player.calls[-1] != "stop"  # loop restarted so the change is audible


def test_sound_controls_do_not_start_audio_when_groovee_sound_is_off(qtbot, tmp_path):
    player = FakePlayer()
    w, _ = ready_window(qtbot, tmp_path, player)
    w.generate_btn.click(); w.sound_cb.setChecked(False); n = len(player.calls)
    d = kit_dialog(w); qtbot.addWidget(d)
    d.rows["kick"].pitch.setValue(5)
    assert len(player.calls) == n


def test_kit_reset_restores_defaults(qtbot, tmp_path):
    from groovee import settings as st
    w, _ = ready_window(qtbot, tmp_path)
    d = kit_dialog(w); qtbot.addWidget(d)
    d.rows["kick"].pitch.setValue(4); d.rows["tom"].enabled.setChecked(False)
    d.reset_btn.click()
    assert d.rows["kick"].pitch.value() == 0 and d.rows["tom"].enabled.isChecked()
    assert st.load().kit["kick"]["pitch"] == 0


def test_saved_kit_is_applied_to_player_on_launch(qtbot, tmp_path):
    player = FakePlayer()
    s = Settings(library_paths=[library(tmp_path)], kit={"kick": {"pitch": 3}})
    w = MainWindow(Engine(s, train_kwargs=FAST), player, Favorites()); qtbot.addWidget(w)
    assert player.kit["kick"].pitch == 3


def test_level_control_feeds_sender_and_saved_midi(qtbot, tmp_path, monkeypatch):
    import mido
    player = FakePlayer(); w, sender = sender_window(qtbot, tmp_path, player)
    d = kit_dialog(w); qtbot.addWidget(d)
    assert all(r.level.value() == 100 for r in d.rows.values())
    d.rows["kick"].level.setValue(45)
    assert sender.kit["kick"].level == 45 and player.kit["kick"].level == 45
    w.generate_btn.click()
    out = tmp_path / "beat.mid"
    monkeypatch.setattr(w, "ask_save_path", lambda: out)
    w.save_btn.click()
    vel = {m.velocity for t in mido.MidiFile(out).tracks for m in t if m.type == "note_on" and m.velocity and m.note == 36}
    assert vel == {45}


# -- Describe (asks the local claude CLI to pick settings) --------------------
from groovee.ai.describe import DescribeError, Request


def describe_window(qtbot, tmp_path, describer, available=True):
    s = Settings(library_paths=[library(tmp_path)])
    eng = Engine(s, train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites(), describer=describer, describe_available=available)
    qtbot.addWidget(w)
    w.start()
    qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    return w


def test_describe_row_hidden_when_claude_unavailable(qtbot, tmp_path):
    w = describe_window(qtbot, tmp_path, lambda t, styles: Request(), available=False)
    assert w.describe_edit.isHidden() and w.describe_btn.isHidden()


def test_describe_applies_settings_and_generates(qtbot, tmp_path):
    seen = {}
    def fake(text, styles):
        seen["text"], seen["styles"] = text, styles
        return Request(style="A", bpm=222, bars=3, allow_fills=True, drums_off=["ride"])
    w = describe_window(qtbot, tmp_path, fake)
    w.describe_edit.setText("fast, 3 bars, fills, no ride")
    w.describe_btn.click()
    qtbot.waitUntil(lambda: w.current is not None, timeout=10000)
    assert seen["text"] == "fast, 3 bars, fills, no ride" and "A" in seen["styles"]
    assert w.bpm_spin.value() == 222 and w.bars_combo.currentText() == "3" and w.fills_cb.isChecked()
    assert len(w.current[0]) == 3 and w.current[1] == 222
    assert w.engine.settings.kit["ride"]["enabled"] is False and w.engine.settings.kit["kick"]["enabled"] is True


def test_describe_leaves_unmentioned_settings_alone(qtbot, tmp_path):
    w = describe_window(qtbot, tmp_path, lambda t, styles: Request(bars=2))
    w.bpm_spin.setValue(150); w.fills_cb.setChecked(True)
    w.describe_edit.setText("two bars"); w.describe_btn.click()
    qtbot.waitUntil(lambda: w.current is not None, timeout=10000)
    assert w.bpm_spin.value() == 150 and w.fills_cb.isChecked()


def test_describe_failure_shows_message_and_does_not_generate(qtbot, tmp_path):
    def boom(text, styles):
        raise DescribeError("Claude took too long to answer. Try again.")
    w = describe_window(qtbot, tmp_path, boom)
    w.describe_edit.setText("anything"); w.describe_btn.click()
    qtbot.waitUntil(lambda: "took too long" in w.status_label.text(), timeout=10000)
    assert w.current is None and w.describe_btn.isEnabled()


def test_describe_ignores_empty_text(qtbot, tmp_path):
    calls = []
    w = describe_window(qtbot, tmp_path, lambda t, s: calls.append(t) or Request())
    w.describe_edit.setText("   "); w.describe_btn.click()
    assert calls == [] and w.current is None


# -- editing the pattern by clicking ------------------------------------------
from PySide6.QtCore import Qt


def test_clicking_a_cell_edits_the_current_beat_and_replays_it(qtbot, tmp_path):
    player = FakePlayer()
    w, _ = ready_window(qtbot, tmp_path, player=player)
    w.generate()
    before = w.current[0]
    bit, bar, step = 4, 0, 7  # crash on an off-beat: never in a generated beat
    assert not before[bar][step] & (1 << bit)
    player.calls.clear()
    qtbot.mouseClick(w.pattern_grid, Qt.LeftButton, pos=w.pattern_grid.cell_rect(bit, bar, step).center())
    assert w.current[0][bar][step] & (1 << bit)
    assert player.calls and player.calls[-1][0] == w.current[0]


def test_edited_beat_is_what_keep_saves(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    w.generate()
    qtbot.mouseClick(w.pattern_grid, Qt.LeftButton, pos=w.pattern_grid.cell_rect(4, 0, 7).center())
    edited = w.current[0]
    w.keep()
    assert w.favorites.list()[-1].pattern == edited


def test_undo_redo_buttons_follow_the_grid_and_replay(qtbot, tmp_path):
    player = FakePlayer()
    w, _ = ready_window(qtbot, tmp_path, player=player)
    w.generate()
    original = w.current[0]
    assert not w.undo_btn.isEnabled() and not w.redo_btn.isEnabled()
    qtbot.mouseClick(w.pattern_grid, Qt.LeftButton, pos=w.pattern_grid.cell_rect(4, 0, 7).center())
    assert w.undo_btn.isEnabled() and not w.redo_btn.isEnabled()
    player.calls.clear()
    w.undo_btn.click()
    assert w.current[0] == original and player.calls[-1][0] == original
    assert w.redo_btn.isEnabled() and not w.undo_btn.isEnabled()
    w.redo_btn.click()
    assert w.current[0] != original


def test_undo_shortcut_undoes_typing_in_describe_box_not_the_pattern(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    w.generate()
    qtbot.mouseClick(w.pattern_grid, Qt.LeftButton, pos=w.pattern_grid.cell_rect(4, 0, 7).center())
    edited = w.current[0]
    w.show(); w.describe_edit.setFocus(); qtbot.waitUntil(w.describe_edit.hasFocus)
    w.describe_edit.setText("hello"); w._undo_key(False)
    assert w.current[0] == edited
    w.pattern_grid.setFocus(); w._undo_key(False)
    assert w.current[0] != edited


def test_tom_groove_checkbox_puts_the_pulse_on_the_toms_and_is_remembered(qtbot, tmp_path):
    w, eng = ready_window(qtbot, tmp_path)
    w.tom_groove_cb.setChecked(True)
    assert eng.settings.tom_groove is True
    w.generate()
    bars = w.current[0]
    assert any(s & 64 for b in bars for s in b) and not any(s & (4 | 8 | 32) for b in bars for s in b)


def test_describe_can_ask_for_a_tom_groove(qtbot, tmp_path):
    w = describe_window(qtbot, tmp_path, lambda t, styles: Request(tom_groove=True))
    w.describe_edit.setText("tom heavy"); w.describe_btn.click()
    qtbot.waitUntil(lambda: w.current is not None, timeout=10000)
    assert w.tom_groove_cb.isChecked() and any(s & 64 for b in w.current[0] for s in b)


# -- tab editor window ---------------------------------------------------------
def test_tab_editor_button_opens_an_editor_with_the_current_beat(qtbot, tmp_path):
    player = FakePlayer()
    w, _ = ready_window(qtbot, tmp_path, player=player)
    w.generate()
    w.tab_editor_btn.click()
    ed = w._tab_editor
    qtbot.addWidget(ed)
    assert ed.bars == list(w.current[0]) and ed.bpm_spin.value() == w.current[1]
    assert ed.player is player


def test_tab_editor_opens_blank_before_any_beat_and_is_reused(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    w.open_tab_editor()
    first = w._tab_editor
    qtbot.addWidget(first)
    assert len(first.bars) == 4 and not any(m for b in first.bars for m in b)
    w.open_tab_editor()
    assert w._tab_editor is first  # no pile of windows


def test_saving_to_library_from_the_editor_retrains_groovee(qtbot, tmp_path):
    w, eng = ready_window(qtbot, tmp_path)
    w.generate()
    w.open_tab_editor()
    ed = w._tab_editor
    qtbot.addWidget(ed)
    root = eng.settings.library_paths[0]
    ed.ask_library_target = lambda: (root, "New Band", "Idea")
    ed.save_to_library()
    assert (root / "New Band" / "Idea.mid").exists()
    styles = lambda: [w.style_combo.itemText(i) for i in range(w.style_combo.count())]
    qtbot.waitUntil(lambda: "New Band" in styles(), timeout=60000)


# -- tap tempo -------------------------------------------------------------------
class StepClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def test_tap_tempo_button_sets_the_tempo(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    clock = StepClock()
    from groovee.tap_tempo import TapTempo
    w._tap = TapTempo(clock)
    for t in (0.0, 0.4, 0.8, 1.2):
        clock.now = t
        w.tap_btn.click()
    assert w.bpm_spin.value() == 150
    assert "150" in w.status_label.text()


def test_tap_tempo_first_tap_leaves_the_tempo_alone_and_says_what_to_do(qtbot, tmp_path):
    w, _ = ready_window(qtbot, tmp_path)
    before = w.bpm_spin.value()
    w.tap_btn.click()
    assert w.bpm_spin.value() == before and "tap" in w.status_label.text().lower()


# -- busy indicator (drum stick spinner) ----------------------------------------------
def test_busy_row_shows_while_learning_and_hides_when_done(qtbot, tmp_path):
    eng = Engine(Settings(library_paths=[library(tmp_path)]), train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites()); qtbot.addWidget(w)
    w.show()
    assert w.busy_row.isHidden()
    w.start()
    assert not w.busy_row.isHidden() and w.spinner.running and "learning" in w.busy_label.text().lower()
    qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    assert w.busy_row.isHidden() and not w.spinner.running


def test_busy_row_shows_while_asking_claude(qtbot, tmp_path):
    import threading
    gate = threading.Event()
    def slow(text, styles):
        gate.wait(10)
        return Request()
    w = describe_window(qtbot, tmp_path, slow)
    w.show()
    w.describe_edit.setText("anything"); w.describe_btn.click()
    assert not w.busy_row.isHidden() and "claude" in w.busy_label.text().lower()
    assert w.progress_bar.isHidden()  # no percentage for this one
    gate.set()
    qtbot.waitUntil(lambda: w.busy_row.isHidden(), timeout=10000)


def test_busy_row_hides_if_learning_fails(qtbot, tmp_path):
    eng = Engine(Settings(library_paths=[library(tmp_path)]), train_kwargs=FAST)
    eng.ensure_trained = lambda progress: (_ for _ in ()).throw(RuntimeError("boom"))
    w = MainWindow(eng, FakePlayer(), Favorites()); qtbot.addWidget(w)
    w.show(); w.start()
    qtbot.waitUntil(lambda: "went wrong" in w.status_label.text(), timeout=20000)
    assert w.busy_row.isHidden()


# -- listening to a guitar riff ------------------------------------------------
from groovee.app.main_window import SettingsDialog  # noqa: E402
from groovee.audio.recorder import RecordError  # noqa: E402
from test_riff import SR as RSR, pluck, step_times  # noqa: E402

RIFF_STEPS = [0, 3, 6, 8, 10, 14]


class FakeRecorder:
    def __init__(self, steps=RIFF_STEPS, error=None, silent=False):
        self.steps, self.error, self.silent, self.calls = steps, error, silent, []

    def devices(self):
        return ["Scarlett 2i2", "MacBook Microphone"]

    def record(self, bpm, bars, device="", channel=0, count_in_bars=1, click=True, on_progress=None, sr=RSR):
        self.calls.append(dict(bpm=bpm, bars=bars, device=device, channel=channel, count_in_bars=count_in_bars))
        if self.error:
            raise RecordError(self.error)
        total = (count_in_bars + bars) * 4 * 60 / bpm
        if self.silent:
            import numpy as np
            return np.zeros(int(total * sr), dtype="float32")
        return pluck(step_times(self.steps, bpm, start=count_in_bars * 4 * 60 / bpm), total)


def listening_window(qtbot, tmp_path, recorder, player=None):
    s = Settings(library_paths=[library(tmp_path)], input_device="Scarlett 2i2", input_channel=1)
    eng = Engine(s, train_kwargs=FAST)
    w = MainWindow(eng, player or FakePlayer(), Favorites(), recorder=recorder)
    qtbot.addWidget(w)
    w.start()
    qtbot.waitUntil(lambda: w.generate_btn.isEnabled(), timeout=60000)
    w.auto_tempo_cb.setChecked(False); w.bpm_spin.setValue(120)
    return w


def test_listen_button_records_with_the_chosen_input_and_shows_what_it_heard(qtbot, tmp_path):
    rec, player = FakeRecorder(), FakePlayer()
    w = listening_window(qtbot, tmp_path, rec, player)
    w.listen_btn.click()
    qtbot.waitUntil(lambda: w.current is not None and w.pattern_grid.riff is not None, timeout=60000)
    assert rec.calls == [dict(bpm=120, bars=1, device="Scarlett 2i2", channel=1, count_in_bars=1)]
    assert {i for i, v in enumerate(w.pattern_grid.riff) if v > 0} == set(RIFF_STEPS)
    pattern, bpm = w.current
    assert len(pattern) == 1 and bpm == 120 and player.calls[-1][0] == pattern
    assert "riff" in w.status_label.text().lower()


def test_the_drums_stop_before_listening_so_they_dont_bleed_into_the_take(qtbot, tmp_path):
    player = FakePlayer()
    w = listening_window(qtbot, tmp_path, FakeRecorder(), player)
    w.generate_btn.click()
    w.listen_btn.click()
    assert "stop" in player.calls
    qtbot.waitUntil(lambda: w.pattern_grid.riff is not None, timeout=60000)


def test_the_riff_follows_the_bars_setting(qtbot, tmp_path):
    rec = FakeRecorder(steps=RIFF_STEPS + [16, 19, 22, 24])
    w = listening_window(qtbot, tmp_path, rec)
    w.bars_combo.setCurrentText("2")
    w.listen_btn.click()
    qtbot.waitUntil(lambda: w.pattern_grid.riff is not None, timeout=60000)
    assert rec.calls[0]["bars"] == 2 and len(w.current[0]) == 2 and len(w.pattern_grid.riff) == 32


def test_a_silent_take_says_so_and_changes_nothing(qtbot, tmp_path):
    w = listening_window(qtbot, tmp_path, FakeRecorder(silent=True))
    w.generate_btn.click(); before = w.current
    w.listen_btn.click()
    qtbot.waitUntil(lambda: "didn't hear" in w.status_label.text().lower(), timeout=60000)
    assert w.current == before and w.pattern_grid.riff is None and w.listen_btn.isEnabled()


def test_a_recording_problem_is_shown_in_plain_english(qtbot, tmp_path):
    w = listening_window(qtbot, tmp_path, FakeRecorder(error="Couldn't open the audio input."))
    w.listen_btn.click()
    qtbot.waitUntil(lambda: "audio input" in w.status_label.text(), timeout=60000)
    assert w.listen_btn.isEnabled() and not w.busy_row.isVisible()


def test_busy_row_shows_while_listening(qtbot, tmp_path):
    w = listening_window(qtbot, tmp_path, FakeRecorder())
    w.show()
    w.listen_btn.click()
    assert w.busy_row.isVisible() and "listening" in w.busy_label.text().lower() and not w.listen_btn.isEnabled()
    qtbot.waitUntil(lambda: w.listen_btn.isEnabled(), timeout=60000)
    assert not w.busy_row.isVisible()


def test_a_normal_generate_clears_the_riff_row(qtbot, tmp_path):
    w = listening_window(qtbot, tmp_path, FakeRecorder())
    w.listen_btn.click()
    qtbot.waitUntil(lambda: w.pattern_grid.riff is not None, timeout=60000)
    w.generate_btn.click()
    assert w.pattern_grid.riff is None


def test_listen_is_off_until_a_style_is_trained(qtbot, tmp_path):
    eng = Engine(Settings(library_paths=[library(tmp_path)]), train_kwargs=FAST)
    w = MainWindow(eng, FakePlayer(), Favorites(), recorder=FakeRecorder()); qtbot.addWidget(w)
    assert not w.listen_btn.isEnabled()


def test_settings_remember_the_input(qtbot, tmp_path):
    w = listening_window(qtbot, tmp_path, FakeRecorder())
    dlg = SettingsDialog(w); qtbot.addWidget(dlg)
    assert dlg.input_combo.currentText() == "Scarlett 2i2" and dlg.channel_spin.value() == 2
    dlg.input_combo.setCurrentText("MacBook Microphone"); dlg.channel_spin.setValue(1)
    assert (w.engine.settings.input_device, w.engine.settings.input_channel) == ("MacBook Microphone", 0)
    from groovee import settings as S
    assert S.load().input_device == "MacBook Microphone"
