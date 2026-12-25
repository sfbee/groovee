import subprocess

import pytest

from groovee.library.names import plain_name
from groovee.stemulate_link import artist_folder, find_stemulate, launch


@pytest.mark.parametrize("value, expected", [
    ("My Band", "My Band"), ("  Spaced  ", "Spaced"), ("", None), ("   ", None), (None, None),
    ("../evil", None), ("a/b", None), ("a\\b", None), (".hidden", None), ("C:thing", None),
])
def test_plain_name(value, expected):
    assert plain_name(value) == expected


def test_find_stemulate_prefers_the_chosen_app_then_standard_places(tmp_path):
    chosen = tmp_path / "Mine" / "Stemulate.app"; chosen.mkdir(parents=True)
    std = tmp_path / "Apps" / "Stemulate.app"; std.mkdir(parents=True)
    assert find_stemulate(str(chosen), search=[tmp_path / "Apps"]) == chosen
    assert find_stemulate("", search=[tmp_path / "Apps"]) == std
    assert find_stemulate(str(tmp_path / "gone.app"), search=[tmp_path / "Apps"]) == std  # stale choice falls back
    assert find_stemulate("", search=[tmp_path / "Nope"]) is None


def test_launch_opens_the_app_and_reports_failure():
    calls = []
    ok = lambda cmd, **kw: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0)
    bad = lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1)
    assert launch("/x/Stemulate.app", run=ok) is True and calls == [["open", "/x/Stemulate.app"]]
    assert launch("/x/Stemulate.app", run=bad) is False

    def boom(cmd, **kw):
        raise OSError("no open")
    assert launch("/x/Stemulate.app", run=boom) is False


def test_artist_folder_is_created_inside_the_library(tmp_path):
    p = artist_folder(tmp_path, " My Band ")
    assert p == tmp_path / "My Band" and p.is_dir()
    assert artist_folder(tmp_path, "My Band") == p  # already there is fine


@pytest.mark.parametrize("bad", ["", "../up", "a/b", ".x"])
def test_artist_folder_refuses_unsafe_names(tmp_path, bad):
    with pytest.raises(ValueError):
        artist_folder(tmp_path, bad)
    assert not [p for p in tmp_path.iterdir()]
