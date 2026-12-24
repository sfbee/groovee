from groovee.kit import PieceKit, default_kit, disabled_mask, kit_from_dict, kit_to_dict
from groovee.drums.vocab import PIECES


def test_default_kit_has_every_piece_enabled_and_neutral():
    k = default_kit()
    assert list(k) == list(PIECES)
    assert all(p == PieceKit(True, 0, 0, 1.0) for p in k.values())
    assert disabled_mask(k) == 0


def test_disabled_mask_sets_bit_per_piece():
    k = default_kit()
    k["crash"] = PieceKit(False, 0, 0, 1.0); k["tom"] = PieceKit(False, 0, 0, 1.0)
    assert disabled_mask(k) == (1 << 4) | (1 << 6)


def test_roundtrip_and_tolerates_junk():
    k = default_kit(); k["kick"] = PieceKit(True, -5, 12, 1.5)
    assert kit_from_dict(kit_to_dict(k)) == k
    k2 = kit_from_dict({"kick": {"pitch": 99, "attack_ms": -4, "decay": 50}, "bogus": {}, "snare": "x"})
    assert k2["kick"].pitch == 12 and k2["kick"].attack_ms == 0 and k2["kick"].decay == 3.0
    assert k2["snare"] == PieceKit(True, 0, 0, 1.0)
