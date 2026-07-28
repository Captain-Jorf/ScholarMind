"""Unit tests for RetrievalService with dense and hybrid modes."""

from __future__ import annotations

from scholarmind.retrieval.reranker import RerankerHook
from scholarmind.retrieval.schemas import (
    RetrievalChunk,
    RetrievalMode,
    RetrievalRequest,
)
from scholarmind.retrieval.service import RetrievalService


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


class FakeRetriever:
    """Fake retriever recording calls."""

    def __init__(self, hits: list[RetrievalChunk], label: str = "fake"):
        self._hits = hits
        self.label = label
        self.calls: list[dict] = []

    def search(self, query, top_k=5, paper_ids=None):
        self.calls.append({"query": query, "top_k": top_k, "paper_ids": paper_ids})
        return self._hits[:top_k]


class TrackingReranker(RerankerHook):
    """Reranker that records invocations."""

    def __init__(self):
        self.called = 0

    def rerank(self, query, chunks):
        self.called += 1
        return chunks


def test_dense_mode_uses_dense_retriever():
    dense = FakeRetriever([_make_chunk("c1", 0.9)], label="dense")
    hybrid = FakeRetriever([_make_chunk("c2", 0.8)], label="hybrid")
    service = RetrievalService(retriever=dense, hybrid_retriever=hybrid)

    req = RetrievalRequest(query="test", top_k=5, mode=RetrievalMode.DENSE)
    result = service.search(req)

    assert len(dense.calls) == 1
    assert len(hybrid.calls) == 0
    assert result.chunks[0].chunk_id == "c1"
    assert result.mode == RetrievalMode.DENSE


def test_hybrid_mode_uses_hybrid_retriever():
    dense = FakeRetriever([_make_chunk("c1", 0.9)], label="dense")
    hybrid = FakeRetriever([_make_chunk("c2", 0.8)], label="hybrid")
    service = RetrievalService(retriever=dense, hybrid_retriever=hybrid)

    req = RetrievalRequest(query="test", top_k=5, mode=RetrievalMode.HYBRID)
    result = service.search(req)

    assert len(hybrid.calls) == 1
    assert len(dense.calls) == 0
    assert result.chunks[0].chunk_id == "c2"
    assert result.mode == RetrievalMode.HYBRID


def test_hybrid_mode_falls_back_to_dense_when_no_hybrid():
    dense = FakeRetriever([_make_chunk("c1", 0.9)])
    service = RetrievalService(retriever=dense, hybrid_retriever=None)

    req = RetrievalRequest(query="test", top_k=5, mode=RetrievalMode.HYBRID)
    result = service.search(req)

    assert len(dense.calls) == 1
    assert result.chunks[0].chunk_id == "c1"


def test_reranker_is_invoked():
    dense = FakeRetriever([_make_chunk("c1", 0.9)])
    reranker = TrackingReranker()
    service = RetrievalService(retriever=dense, reranker=reranker)

    req = RetrievalRequest(query="test", top_k=5)
    service.search(req)

    assert reranker.called == 1


def test_search_chunks_default_mode_is_dense():
    dense = FakeRetriever([_make_chunk("c1", 0.9)])
    hybrid = FakeRetriever([_make_chunk("c2", 0.8)])
    service = RetrievalService(retriever=dense, hybrid_retriever=hybrid)

    chunks = service.search_chunks(query="test", top_k=3)

    assert len(dense.calls) == 1
    assert len(hybrid.calls) == 0
    assert chunks[0].chunk_id == "c1"


def test_search_chunks_propagates_paper_ids():
    dense = FakeRetriever([_make_chunk("c1", 0.9)])
    service = RetrievalService(retriever=dense)

    service.search_chunks(query="test", top_k=3, paper_ids=["paper-1", "paper-2"])

    assert dense.calls[0]["paper_ids"] == ["paper-1", "paper-2"]


def test_result_contains_correct_total_hits():
    dense = FakeRetriever(
        [_make_chunk("c1", 0.9), _make_chunk("c2", 0.7), _make_chunk("c3", 0.5)]
    )
    service = RetrievalService(retriever=dense)

    req = RetrievalRequest(query="test", top_k=3)
    result = service.search(req)

    assert result.total_hits == 3
    assert result.query == "test"
    assert result.top_k == 3