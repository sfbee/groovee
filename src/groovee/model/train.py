import hashlib
import random
from dataclasses import dataclass, field
from typing import Callable

import torch
from torch import nn

from ..data.dataset import DatasetBundle
from ..data.tokens import NONE_ARTIST, NONE_GENRE, PAD, Vocab, encode
from ..library.scanner import Song
from ..paths import app_support_dir
from .transformer import GrooveModel

MAX_LEN = 72  # BOS + genre + artist + 4 bars x 16 steps + EOS = 68


@dataclass
class TrainedModel:
    model: GrooveModel
    vocab: Vocab
    config: dict
    fingerprint: str = ""
    history: list[float] = field(default_factory=list)


def pick_device(device: str | None = None) -> str:
    if device:
        return device
    return "mps" if torch.backends.mps.is_available() else "cpu"


def library_fingerprint(songs: list[Song], artist_genres: dict[str, str] | None = None) -> str:
    h = hashlib.sha256()
    for s in sorted(songs, key=lambda s: str(s.path)):
        try:
            mt = s.path.stat().st_mtime_ns
        except OSError:
            mt = 0
        h.update(f"{s.path}|{mt}|{s.artist}\n".encode())
    for k, v in sorted((artist_genres or {}).items()):
        h.update(f"{k}={v}\n".encode())
    return h.hexdigest()


def _batches(examples, vocab, batch_size, rng, cond_dropout):
    order = list(range(len(examples)))
    rng.shuffle(order)
    for i in range(0, len(order), batch_size):
        seqs = []
        for j in order[i:i + batch_size]:
            e = examples[j]
            seq = encode(e.pattern, e.artist, e.genre, vocab)
            if rng.random() < cond_dropout:
                seq[1] = NONE_GENRE
            if rng.random() < cond_dropout:
                seq[2] = NONE_ARTIST
            seqs.append(seq)
        n = max(len(s) for s in seqs)
        yield torch.tensor([s + [PAD] * (n - len(s)) for s in seqs])


def _loss(model, ids, crit):
    logits = model(ids[:, :-1])
    target = ids[:, 1:].clone()
    target[:, :2] = PAD  # don't learn to predict the conditioning tokens
    return crit(logits.reshape(-1, logits.shape[-1]), target.reshape(-1))


def train(bundle: DatasetBundle, vocab: Vocab, progress: Callable[[float], None],
          device: str | None = None, max_epochs: int = 40, d_model: int = 128,
          n_layers: int = 4, n_heads: int = 4, batch_size: int = 64, lr: float = 3e-4,
          patience: int = 4, fingerprint: str = "", seed: int = 0) -> TrainedModel:
    dev = pick_device(device)
    torch.manual_seed(seed)
    rng = random.Random(seed)
    cfg = dict(d_model=d_model, n_layers=n_layers, n_heads=n_heads, max_len=MAX_LEN)
    model = GrooveModel(vocab.size, **cfg).to(dev)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    crit = nn.CrossEntropyLoss(ignore_index=PAD)
    history: list[float] = []
    best, best_state, bad = float("inf"), None, 0
    held = bundle.val or bundle.train
    for epoch in range(max_epochs):
        model.train()
        for ids in _batches(bundle.train, vocab, batch_size, rng, 0.1):
            ids = ids.to(dev)
            opt.zero_grad()
            _loss(model, ids, crit).backward()
            opt.step()
        model.eval()
        with torch.no_grad():
            losses = [_loss(model, ids.to(dev), crit).item()
                      for ids in _batches(held, vocab, 256, random.Random(0), 0.0)]
        val = sum(losses) / max(1, len(losses))
        history.append(val)
        if val < best - 1e-4:
            best, bad = val, 0
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
        progress(min(0.99, (epoch + 1) / max_epochs))
        if bad >= patience:
            break
    if best_state:
        model.load_state_dict(best_state)
    model.to("cpu").eval()
    progress(1.0)
    return TrainedModel(model, vocab, cfg, fingerprint, history)


def _model_file():
    d = app_support_dir() / "model"
    d.mkdir(exist_ok=True)
    return d / "groovee.pt"


def save(tm: TrainedModel) -> None:
    torch.save({"state": tm.model.state_dict(), "artists": tm.vocab.artists,
                "genres": tm.vocab.genres, "config": tm.config,
                "fingerprint": tm.fingerprint, "history": tm.history}, _model_file())


def load() -> TrainedModel | None:
    f = _model_file()
    if not f.exists():
        return None
    try:
        d = torch.load(f, map_location="cpu", weights_only=False)
        if d["config"].get("max_len", 0) < MAX_LEN:
            return None  # saved before 3-4 bar support; retrain
        vocab = Vocab(tuple(d["artists"]), tuple(d["genres"]))
        model = GrooveModel(vocab.size, **d["config"])
        model.load_state_dict(d["state"])
        model.eval()
        return TrainedModel(model, vocab, d["config"], d["fingerprint"], d["history"])
    except Exception:
        return None
