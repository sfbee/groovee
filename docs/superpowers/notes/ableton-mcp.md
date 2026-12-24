# AbletonMCP protocol (read from ~/REPOS/ableton-mcp, ahujasid/ableton-mcp)

- Remote Script inside Ableton listens on TCP **localhost:9877**; one JSON document per message, no newline framing.
- Request: `{"type": "<command>", "params": {...}}`; response: `{"status": "success"|"error", "result": ..., "message": ...}`.
- Commands used by Groovee: `get_session_info` (-> `track_count`), `create_midi_track` (`index` -1 = append), `create_clip` (`track_index`, `clip_index`, `length` in beats), `add_notes_to_clip` (`notes`: `{pitch, start_time, duration, velocity}`), `set_clip_name`, `set_tempo` (`tempo`), `fire_clip`.
- Groovee does not load an instrument; the user drops a Drum Rack on the "Groovee Drums" track.
