import pytest

from groovee.data.tokens import BOS, EOS, NONE_ARTIST, NONE_GENRE, Vocab, decode, encode

P1 = (tuple([1, 0, 0, 0, 2, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0, 0]),)


def test_encode_decode_roundtrip():
    v = Vocab.build(["A", "B"], ["pop-punk"])
    toks = encode(P1, "A", "pop-punk", v)
    assert toks[0] == BOS and toks[-1] == EOS
    assert decode(toks) == P1


def test_two_bar_roundtrip():
    v = Vocab.build(["A"], ["g"])
    p2 = P1 + P1
    assert decode(encode(p2, "A", "g", v)) == p2


def test_unknown_artist_maps_to_none_token():
    v = Vocab.build(["A"], ["g"])
    assert v.artist_id("ZZZ") == NONE_ARTIST
    assert v.genre_id("zzz") == NONE_GENRE
    assert v.artist_id("A") != NONE_ARTIST


def test_decode_rejects_wrong_length():
    v = Vocab.build(["A"], ["g"])
    toks = encode(P1, "A", "g", v)
    with pytest.raises(ValueError):
        decode(toks[:-5] + [EOS])
