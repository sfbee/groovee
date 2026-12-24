import json
import subprocess

import pytest

from groovee.ai.describe import DescribeError, describe, parse_reply

STYLES = ["Dillinger Four", "Minor Threat", "Weezer", "pop-punk", "hardcore"]


def reply(**kw):
    return json.dumps(kw)


def test_parse_valid_reply():
    r = parse_reply(reply(style="Dillinger Four", bpm=170, bars=2, fills=True, drums_off=["ride"]), STYLES)
    assert (r.style, r.bpm, r.bars, r.allow_fills, r.drums_off) == ("Dillinger Four", 170, 2, True, ["ride"])


def test_parse_clamps_and_drops_unknowns():
    r = parse_reply(reply(style="Beatles", blend="hardcore", bpm=999, bars=9, drums_off=["cowbell", "tom"]), STYLES)
    assert r.style is None and r.blend == "hardcore"
    assert r.bpm == 260 and r.bars == 4 and r.drums_off == ["tom"]


def test_parse_matches_style_case_insensitively():
    assert parse_reply(reply(style="minor threat"), STYLES).style == "Minor Threat"


def test_parse_finds_json_inside_chatter_and_fences():
    text = "Sure!\n```json\n" + reply(bpm=150) + "\n```"
    assert parse_reply(text, STYLES).bpm == 150


def test_parse_rejects_non_json():
    with pytest.raises(DescribeError):
        parse_reply("I cannot do that", STYLES)


def test_omitted_fields_mean_leave_alone():
    r = parse_reply(reply(style="Weezer"), STYLES)
    assert r.bpm is None and r.bars is None and r.allow_fills is None and r.drums_off == []


def fake_run(stdout="", code=0, calls=None):
    def run(cmd, **kw):
        if calls is not None:
            calls.append((cmd, kw))
        return subprocess.CompletedProcess(cmd, code, stdout, "boom")
    return run


def test_describe_calls_claude_cli_and_parses_result_field():
    calls = []
    out = json.dumps({"result": reply(style="Weezer", bpm=120)})
    r = describe("slow weezer", STYLES, run=fake_run(out, calls=calls), claude_path="/x/claude")
    assert r.style == "Weezer" and r.bpm == 120
    cmd, kw = calls[0]
    assert cmd[0] == "/x/claude" and "-p" in cmd and "slow weezer" in " ".join(cmd)
    assert kw["timeout"] and kw["cwd"]  # runs outside the project so no CLAUDE.md is loaded


def test_describe_reports_cli_failure_in_plain_english():
    with pytest.raises(DescribeError, match="Claude"):
        describe("x", STYLES, run=fake_run("", code=1), claude_path="/x/claude")


def test_describe_reports_timeout():
    def run(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, 1)
    with pytest.raises(DescribeError, match="took too long"):
        describe("x", STYLES, run=run, claude_path="/x/claude")


def test_describe_without_claude_installed():
    with pytest.raises(DescribeError, match="isn't installed"):
        describe("x", STYLES, run=fake_run(), claude_path=None)


def test_parse_tom_groove_flag():
    assert parse_reply(reply(tom_groove=True), STYLES).tom_groove is True
    assert parse_reply(reply(bpm=150), STYLES).tom_groove is None
