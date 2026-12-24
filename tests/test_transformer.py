import torch

from groovee.model.transformer import GrooveModel


def test_forward_shape():
    m = GrooveModel(vocab_size=140, d_model=32, n_layers=2, n_heads=2, max_len=40)
    ids = torch.randint(0, 140, (3, 36))
    assert m(ids).shape == (3, 36, 140)


def test_causal_future_tokens_do_not_change_past_logits():
    m = GrooveModel(vocab_size=140, d_model=32, n_layers=2, n_heads=2, max_len=40).eval()
    a = torch.randint(3, 140, (1, 20)); b = a.clone(); b[0, 15:] = 5
    with torch.no_grad():
        assert torch.allclose(m(a)[:, :14], m(b)[:, :14], atol=1e-5)
