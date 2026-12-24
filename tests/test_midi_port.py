import time

from groovee.ableton.midi_port import MidiPortSender

P = (tuple([1 | 4, 0, 4, 0, 2 | 4, 0, 4, 0, 1 | 4, 0, 4, 0, 2 | 4, 0, 4, 0]),)


class FakeOut:
    def __init__(self):
        self.sent, self.opened, self.closed = [], None, False

    def open_virtual_port(self, name):
        self.opened = name

    def send_message(self, msg):
        self.sent.append(list(msg))

    def close_port(self):
        self.closed = True


def test_open_failure_returns_false():
    def boom():
        raise RuntimeError("no coremidi")
    assert MidiPortSender(out_factory=boom).open() is False


def test_open_creates_virtual_port_named_groovee():
    out = FakeOut()
    s = MidiPortSender(out_factory=lambda: out)
    assert s.open() is True and out.opened == "Groovee"


def test_notes_sent_on_channel_10():
    out = FakeOut(); s = MidiPortSender(out_factory=lambda: out); s.open()
    s.send_loop(P, 260)
    time.sleep(0.5)
    s.stop()
    note_msgs = [m for m in out.sent if m[0] & 0xF0 in (0x90, 0x80)]
    assert note_msgs and all(m[0] & 0x0F == 9 for m in note_msgs)
    assert {m[1] for m in note_msgs} >= {36, 38, 42}


def test_stop_sends_all_notes_off():
    out = FakeOut(); s = MidiPortSender(out_factory=lambda: out); s.open()
    s.send_loop(P, 260); time.sleep(0.2); s.stop()
    assert [0xB9, 123, 0] in out.sent
    n = len(out.sent); time.sleep(0.3)
    assert len(out.sent) == n  # nothing more after stop
    assert not s.active


def test_new_pattern_replaces_old_without_second_thread():
    out = FakeOut(); s = MidiPortSender(out_factory=lambda: out); s.open()
    s.send_loop(P, 260); t1 = s._thread
    s.send_loop(P, 260)
    assert s._thread is t1
    s.stop()


class TimedOut(FakeOut):
    def send_message(self, msg):
        self.sent.append(list(msg))
        self.times = getattr(self, "times", []) + [time.perf_counter()]


def test_sends_midi_clock_24_per_beat():
    out = FakeOut(); s = MidiPortSender(out_factory=lambda: out); s.open()
    s.send_loop(P, 240)                      # 1 bar = 4 beats = 1 s at 240 BPM
    time.sleep(1.3); s.stop()
    clocks = sum(1 for m in out.sent if m == [0xF8])
    assert 24 * 4 <= clocks <= 24 * 6        # about 1.3 s = 5.2 beats


def test_sends_start_first_and_stop_last():
    out = FakeOut(); s = MidiPortSender(out_factory=lambda: out); s.open()
    s.send_loop(P, 260); time.sleep(0.2); s.stop()
    assert out.sent[0] == [0xFA]
    assert [0xFC] in out.sent


def test_tempo_change_takes_effect_within_the_loop():
    out = TimedOut(); s = MidiPortSender(out_factory=lambda: out); s.open()
    s.send_loop(P, 120); time.sleep(0.4)
    s.send_loop(P, 240); time.sleep(0.5); s.stop()
    clock_times = [t for m, t in zip(out.sent, out.times) if m == [0xF8]]
    last = clock_times[-12:]
    gaps = sorted(b - a for a, b in zip(last, last[1:]))
    assert gaps[len(gaps) // 2] < 0.015      # 240 BPM clock = 10.4 ms; 120 BPM would be 20.8 ms


def test_kit_levels_set_note_velocity_and_change_live():
    from groovee.kit import PieceKit, default_kit
    out = FakeOut(); s = MidiPortSender(out_factory=lambda: out); s.open()
    k = default_kit(); k["kick"] = PieceKit(level=40)
    s.set_kit(k); s.send_loop(P, 260); time.sleep(0.3)
    kicks = [m for m in out.sent if m[0] == 0x99 and m[1] == 36]
    assert kicks and all(m[2] == 40 for m in kicks)
    k2 = default_kit(); k2["kick"] = PieceKit(level=110)
    s.set_kit(k2); n = len(out.sent); time.sleep(0.8); s.stop()
    later = [m for m in out.sent[n:] if m[0] == 0x99 and m[1] == 36]
    assert later and all(m[2] == 110 for m in later)
