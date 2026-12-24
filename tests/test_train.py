from pathlib import Path

import torch

from groovee.data.dataset import DatasetBundle, Example
from groovee.data.tokens import Vocab, encode
from groovee.library.scanner import Song
from groovee.model import train as T

G = tuple([1 | 4, 0, 4, 0, 2 | 4, 0, 4, 0, 1 | 4, 0, 4, 0, 2 | 4, 0, 4, 0])
G2 = tuple([1 | 4, 0, 4, 1, 2 | 4, 0, 4, 0, 1 | 4, 0, 4, 0, 2 | 4, 0, 4, 2])


def tiny_bundle():
    ex = [Example("A", "g", (G,), Path("a")) for _ in range(40)] + [Example("B", "g", (G2,), Path("b")) for _ in range(40)]
    return DatasetBundle(train=ex, val=ex[:5] + ex[-5:])


KW = dict(device="cpu", max_epochs=3, d_model=32, n_layers=2, n_heads=2, batch_size=16)


def test_train_reduces_loss_on_synthetic_data():
    v = Vocab.build(["A", "B"], ["g"])
    tm = T.train(tiny_bundle(), v, lambda f: None, **KW)
    assert tm.history[-1] < tm.history[0]


def test_progress_callback_monotonic_ends_at_1():
    seen = []
    v = Vocab.build(["A", "B"], ["g"])
    T.train(tiny_bundle(), v, seen.append, **KW)
    assert seen == sorted(seen) and seen[-1] == 1.0


def test_save_load_roundtrip_same_logits(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    v = Vocab.build(["A", "B"], ["g"])
    tm = T.train(tiny_bundle(), v, lambda f: None, fingerprint="abc", **KW)
    T.save(tm)
    tm2 = T.load()
    ids = torch.tensor([encode((G,), "A", "g", v)])
    tm.model.eval(); tm2.model.eval()
    with torch.no_grad():
        assert torch.allclose(tm.model(ids), tm2.model(ids), atol=1e-6)
    assert tm2.fingerprint == "abc" and tm2.vocab == v


def test_fingerprint_changes_when_file_added(tmp_path):
    f1 = tmp_path / "a.mid"; f1.write_bytes(b"x")
    s1 = [Song(f1, "A", "a", False)]
    f2 = tmp_path / "b.mid"; f2.write_bytes(b"x")
    s2 = s1 + [Song(f2, "A", "b", False)]
    assert T.library_fingerprint(s1) != T.library_fingerprint(s2)
    assert T.library_fingerprint(s1) != T.library_fingerprint(s1, {"A": "hardcore"})


def test_load_returns_none_when_no_model(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    assert T.load() is None


def test_model_context_fits_four_bars_plus_conditioning():
    assert T.MAX_LEN >= 3 + 64 + 1


def test_load_rejects_model_saved_with_short_context(tmp_path, monkeypatch):
    monkeypatch.setenv("GROOVEE_HOME", str(tmp_path))
    v = Vocab.build(["A", "B"], ["g"])
    tm = T.train(tiny_bundle(), v, lambda f: None, **KW)
    tm.config = dict(tm.config, max_len=40)
    T.save(tm)
    assert T.load() is None  # an old model could not generate 4 bars
