"""Unit tests for HybridRetriever (RRF fusion)."""

from __future__ import annotations

from scholarmind.retrieval.hybrid import HybridRetriever
from scholarmind.retrieval.schemas import RetrievalChunk


def _make_chunk(chunk_id: str, score: float) -> RetrievalChunk:
    return RetrievalChunk(
        chunk_id=chunk_id,
        paper_id="paper-1",
        paper_title="Test Paper",
        section_name="introduction",
        page_number=1,
        text=f"Text for {chunk_id}",
        score=score,
    )


class FakeDenseRetriever:
    def __init__(self, hits: list[RetrievalChunk]):
        self._hits = hits

    def search(self, query, top_k=5, paper_ids=None):
        return self._hits[:top_k]


class FakeSparseRetriever:
    def __init__(self, hits: list[RetrievalChunk]):
        self._hits = hits

    def search(self, query, top_k=5, paper_ids=None):
        return self._hits[:top_k]


def test_rrf_fusion_combines_both_sources():
    """RRF produces results from both dense and sparse."""
    dense_hits = [_make_chunk("c1", 0.9), _make_chunk("c2", 0.7)]
    sparse_hits = [_make_chunk("c3", 5.0), _make_chunk("c1", 3.0)]

    hybrid = HybridRetriever(
        dense_retriever=FakeDenseRetriever(dense_hits),
        sparse_retriever=FakeSparseRetriever(sparse_hits),
    )
    results = hybrid.search("test query", top_k=5)

    result_ids = {r.chunk_id for r in results}
    assert "c1" in result_ids
    assert "c2" in result_ids
    assert "c3" in result_ids


def test_rrf_overlapping_chunk_gets_higher_score():
    """Chunk appearing in both lists gets higher RRF score."""
    dense_hits = [_make_chunk("c1", 0.9), _make_chunk("c2", 0.5)]
    sparse_hits = [_make_chunk("c1", 5.0), _make_chunk("c3", 2.0)]

    hybrid = HybridRetriever(
        dense_retriever=FakeDenseRetriever(dense_hits),
        sparse_retriever=FakeSparseRetriever(sparse_hits),
    )
    results = hybrid.search("test query", top_k=5)

    c1_score = next(r.score for r in results if r.chunk_id == "c1")
    c2_score = next(r.score for r in results if r.chunk_id == "c2")
    c3_score = next(r.score for r in results if r.chunk_id == "c3")

    assert c1_score > c2_score
    assert c1_score > c3_score


def test_rrf_respects_top_k():
    """RRF returns at most top_k results."""
    dense_hits = [_make_chunk(f"d{i}", 1.0 - i * 0.1) for i in range(5)]
    sparse_hits = [_make_chunk(f"s{i}", 5.0 - i) for i in range(5)]

    hybrid = HybridRetriever(
        dense_retriever=FakeDenseRetriever(dense_hits),
        sparse_retriever=FakeSparseRetriever(sparse_hits),
    )
    results = hybrid.search("test", top_k=3)
    assert len(results) <= 3


def test_rrf_sorted_descending():
    """RRF results are sorted by descending score."""
    dense_hits = [_make_chunk("c1", 0.9), _make_chunk("c2", 0.5)]
    sparse_hits = [_make_chunk("c2", 5.0), _make_chunk("c3", 2.0)]

    hybrid = HybridRetriever(
        dense_retriever=FakeDenseRetriever(dense_hits),
        sparse_retriever=FakeSparseRetriever(sparse_hits),
    )
    results = hybrid.search("test", top_k=5)
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)


def test_rrf_empty_dense():
    """RRF works when dense returns nothing."""
    sparse_hits = [_make_chunk("c1", 5.0)]

    hybrid = HybridRetriever(
        dense_retriever=FakeDenseRetriever([]),
        sparse_retriever=FakeSparseRetriever(sparse_hits),
    )
    results = hybrid.search("test", top_k=5)
    assert len(results) == 1
    assert results[0].chunk_id == "c1"


def test_rrf_empty_sparse():
    """RRF works when sparse returns nothing."""
    dense_hits = [_make_chunk("c1", 0.9)]

    hybrid = HybridRetriever(
        dense_retriever=FakeDenseRetriever(dense_hits),
        sparse_retriever=FakeSparseRetriever([]),
    )
    results = hybrid.search("test", top_k=5)
    assert len(results) == 1
    assert results[0].chunk_id == "c1"


def test_rrf_both_empty():
    """RRF returns empty list when both sources return nothing."""
    hybrid = HybridRetriever(
        dense_retriever=FakeDenseRetriever([]),
        sparse_retriever=FakeSparseRetriever([]),
    )
    results = hybrid.search("test", top_k=5)
    assert results == []


def test_rrf_custom_k():
    """Custom rrf_k parameter changes score distribution."""
    dense_hits = [_make_chunk("c1", 0.9)]
    sparse_hits = [_make_chunk("c1", 5.0)]

    hybrid_low = HybridRetriever(
        dense_retriever=FakeDenseRetriever(dense_hits),
        sparse_retriever=FakeSparseRetriever(sparse_hits),
        rrf_k=10,
    )
    hybrid_high = HybridRetriever(
        dense_retriever=FakeDenseRetriever(dense_hits),
        sparse_retriever=FakeSparseRetriever(sparse_hits),
        rrf_k=100,
    )

    score_low = hybrid_low.search("test", top_k=1)[0].score
    score_high = hybrid_high.search("test", top_k=1)[0].score

    # Lower k gives higher individual RRF score
    assert score_low > score_high