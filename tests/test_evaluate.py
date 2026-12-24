from pathlib import Path

from groovee.data.dataset import DatasetBundle, Example
from groovee.data.tokens import Vocab
from groovee.model.evaluate import near_copy_rate, markov_val_loss, rule_pass_rate
from groovee.model.markov import MarkovModel

K, S, H = 1, 2, 4
GOOD = tuple([K | H, 0, H, 0, S | H, 0, H, 0, K | H, 0, H, 0, S | H, 0, H, 0])
OTHER = tuple([K | H, 0, H, K, S | H, 0, H, 0, K | H, 0, H, 0, S | H, 0, H, 0])
BAD = tuple([0] * 16)


def test_rule_pass_rate():
    assert rule_pass_rate([(GOOD,), (OTHER,)]) == 1.0
    assert rule_pass_rate([(GOOD,), (BAD,)]) == 0.5
    assert rule_pass_rate([]) == 0.0


def test_near_copy_rate_zero_on_disjoint_sets():
    assert near_copy_rate([(OTHER,)], {(GOOD,)}) == 0.0
    assert near_copy_rate([(GOOD,), (OTHER,)], {(GOOD,)}) == 0.5


def test_markov_val_loss_is_finite_and_lower_for_seen_patterns():
    mk = MarkovModel(); mk.fit({"A": [(GOOD,)] * 10})
    seen = [Example("A", "g", (GOOD,), Path("x"))]
    unseen = [Example("A", "g", (OTHER,), Path("x"))]
    a, b = markov_val_loss(mk, seen), markov_val_loss(mk, unseen)
    assert 0 < a < b < 50
