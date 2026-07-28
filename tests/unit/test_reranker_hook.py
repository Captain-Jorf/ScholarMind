"""Unit tests for RerankerHook (no-op in v0.5.0)."""

from __future__ import annotations

from scholarmind.retrieval.reranker import RerankerHook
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


def test_rerank_returns_same_list():
    """No-op reranker returns the same chunks in same order."""
    chunks = [_make_chunk("c1", 0.9), _make_chunk("c2", 0.5), _make_chunk("c3", 0.2)]
    reranker = RerankerHook()
    result = reranker.rerank(query="test", chunks=chunks)
    assert result == chunks


def test_rerank_empty_list():
    """No-op reranker handles empty list."""
    reranker = RerankerHook()
    result = reranker.rerank(query="test", chunks=[])
    assert result == []


def test_rerank_preserves_scores():
    """No-op reranker does not modify scores."""
    chunks = [_make_chunk("c1", 0.9), _make_chunk("c2", 0.5)]
    reranker = RerankerHook()
    result = reranker.rerank(query="test", chunks=chunks)
    assert result[0].score == 0.9
    assert result[1].score == 0.5