import json
import socketserver
import threading

import pytest

from groovee.ableton.mcp_push import push_pattern

K, S, H = 1, 2, 4
P = (tuple([K | H, 0, H, 0, S | H, 0, H, 0, K | H, 0, H, 0, S | H, 0, H, 0]),)


class Fake:
    def __init__(self, fail_on=None, track_count=3):
        self.commands, self.fail_on, self.track_count = [], fail_on, track_count
        fake = self

        class H_(socketserver.BaseRequestHandler):
            def handle(self):
                while True:
                    data = self.request.recv(65536)
                    if not data:
                        return
                    cmd = json.loads(data)
                    fake.commands.append(cmd)
                    if cmd["type"] == fake.fail_on:
                        resp = {"status": "error", "message": "boom"}
                    elif cmd["type"] == "get_session_info":
                        resp = {"status": "success", "result": {"track_count": fake.track_count}}
                    else:
                        resp = {"status": "success", "result": {}}
                    self.request.sendall(json.dumps(resp).encode())

        self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), H_)
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown(); self.server.server_close()


@pytest.fixture
def fake():
    f = Fake(); yield f; f.close()


def test_builds_clip_with_expected_notes(fake):
    r = push_pattern(P, 180, port=fake.port)
    assert r.ok
    types = [c["type"] for c in fake.commands]
    assert types == ["get_session_info", "create_midi_track", "set_track_name", "create_clip",
                     "add_notes_to_clip", "set_clip_name", "fire_clip"]
    clip = next(c for c in fake.commands if c["type"] == "create_clip")["params"]
    assert clip == {"track_index": 3, "clip_index": 0, "length": 4.0}
    notes = next(c for c in fake.commands if c["type"] == "add_notes_to_clip")["params"]["notes"]
    assert len(notes) == 12
    kicks = sorted(n["start_time"] for n in notes if n["pitch"] == 36)
    assert kicks == [0.0, 2.0]
    assert {n["pitch"] for n in notes} == {36, 38, 42}


def test_two_bars_make_eight_beat_clip(fake):
    push_pattern(P + P, 180, port=fake.port)
    clip = next(c for c in fake.commands if c["type"] == "create_clip")["params"]
    assert clip["length"] == 8.0


def test_tempo_only_set_when_asked(fake):
    push_pattern(P, 180, port=fake.port)
    assert "set_tempo" not in [c["type"] for c in fake.commands]
    push_pattern(P, 180, port=fake.port, set_tempo=True)
    assert [c for c in fake.commands if c["type"] == "set_tempo"][0]["params"] == {"tempo": 180}


def test_unreachable_ableton_returns_failed_result_not_exception():
    r = push_pattern(P, 180, port=1, timeout=0.5)
    assert not r.ok and "ableton" in r.message.lower()


def test_error_response_returns_failed_result():
    f = Fake(fail_on="create_clip")
    try:
        r = push_pattern(P, 180, port=f.port)
        assert not r.ok and "boom" in r.message
    finally:
        f.close()


def test_set_live_tempo_sends_tempo_command(fake):
    from groovee.ableton.mcp_push import set_live_tempo
    r = set_live_tempo(172, port=fake.port)
    assert r.ok and [c["type"] for c in fake.commands] == ["set_tempo"]
    assert fake.commands[0]["params"] == {"tempo": 172}


def test_set_live_tempo_unreachable_returns_failed_result():
    from groovee.ableton.mcp_push import set_live_tempo
    assert not set_live_tempo(172, port=1, timeout=0.5).ok


def test_kit_levels_become_clip_note_velocities(fake):
    from groovee.kit import PieceKit, default_kit
    k = default_kit(); k["kick"] = PieceKit(level=64)
    push_pattern(P, 180, port=fake.port, kit=k)
    notes = next(c for c in fake.commands if c["type"] == "add_notes_to_clip")["params"]["notes"]
    assert {n["velocity"] for n in notes if n["pitch"] == 36} == {64}
    assert {n["velocity"] for n in notes if n["pitch"] == 38} == {100}
