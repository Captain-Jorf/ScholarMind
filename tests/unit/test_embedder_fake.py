"""Unit tests for the deterministic fake embedder."""

from scholarmind.indexing.embedder import DEFAULT_DIM, FakeEmbedder


def test_dimension_matches_default():
    e = FakeEmbedder()
    vecs = e.encode(["hello"])
    assert e.dim == DEFAULT_DIM
    assert len(vecs[0]) == DEFAULT_DIM


def test_is_deterministic():
    e = FakeEmbedder()
    v1 = e.encode(["same text"])[0]
    v2 = e.encode(["same text"])[0]
    assert v1 == v2


def test_different_text_different_vector():
    e = FakeEmbedder()
    v1 = e.encode(["one"])[0]
    v2 = e.encode(["two"])[0]
    assert v1 != v2