import json
import socket
from dataclasses import dataclass

from ..data.tokens import Pattern
from ..drums.vocab import BIT_TO_NOTE, N_PIECES, STEPS_PER_BAR
from ..kit import Kit, velocities

DEFAULT_PORT = 9877


@dataclass
class PushResult:
    ok: bool
    message: str


class _Error(Exception):
    pass


def _call(sock: socket.socket, type_: str, params: dict | None = None) -> dict:
    sock.sendall(json.dumps({"type": type_, "params": params or {}}).encode())
    buf = b""
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            raise _Error("Ableton closed the connection.")
        buf += chunk
        try:
            resp = json.loads(buf)
            break
        except ValueError:
            continue
    if resp.get("status") != "success":
        raise _Error(f"Ableton said: {resp.get('message', 'unknown error')}")
    return resp.get("result") or {}


def push_pattern(pattern: Pattern, bpm: int, track_name: str = "Groovee Drums", *, host: str = "127.0.0.1",
                 port: int = DEFAULT_PORT, set_tempo: bool = False, fire: bool = True,
                 timeout: float = 5.0, kit: Kit | None = None) -> PushResult:
    """Create a MIDI track + clip in the running Ableton session via the AbletonMCP remote script."""
    vel = velocities(kit)
    notes = [
        {"pitch": BIT_TO_NOTE[b], "start_time": i * 0.25, "duration": 0.2, "velocity": vel[b]}
        for i, mask in enumerate(m for bar in pattern for m in bar)
        for b in range(N_PIECES) if mask & (1 << b)
    ]
    length = len(pattern) * STEPS_PER_BAR * 0.25
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.settimeout(timeout)
            track = int(_call(s, "get_session_info").get("track_count", 0))
            _call(s, "create_midi_track", {"index": -1})
            _call(s, "set_track_name", {"track_index": track, "name": track_name})
            _call(s, "create_clip", {"track_index": track, "clip_index": 0, "length": length})
            _call(s, "add_notes_to_clip", {"track_index": track, "clip_index": 0, "notes": notes})
            _call(s, "set_clip_name", {"track_index": track, "clip_index": 0, "name": "Groovee beat"})
            if set_tempo:
                _call(s, "set_tempo", {"tempo": bpm})
            if fire:
                _call(s, "fire_clip", {"track_index": track, "clip_index": 0})
    except _Error as e:
        return PushResult(False, str(e))
    except OSError:
        return PushResult(False, "Couldn't reach Ableton. Is Live open with the AbletonMCP control surface on?")
    return PushResult(True, f"Added a clip on the “{track_name}” track. Drop a Drum Rack on it to hear it.")


def set_live_tempo(bpm: int, *, host: str = "127.0.0.1", port: int = DEFAULT_PORT, timeout: float = 2.0) -> PushResult:
    """Set Ableton's song tempo through the AbletonMCP remote script."""
    try:
        with socket.create_connection((host, port), timeout=timeout) as s:
            s.settimeout(timeout)
            _call(s, "set_tempo", {"tempo": bpm})
    except _Error as e:
        return PushResult(False, str(e))
    except OSError:
        return PushResult(False, "Couldn't reach Ableton to set the tempo.")
    return PushResult(True, f"Ableton tempo set to {bpm} BPM.")
