from pathlib import Path
from groovee import paths


def test_app_support_dir_honors_env(tmp_path, monkeypatch):
    target = tmp_path / "gh"
    monkeypatch.setenv("GROOVEE_HOME", str(target))
    assert paths.app_support_dir() == target
    assert target.exists()


def test_resource_resolves_from_source_tree():
    assert isinstance(paths.resource("samples"), Path)
