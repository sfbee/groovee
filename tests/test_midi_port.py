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
