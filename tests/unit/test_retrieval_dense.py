"""Unit tests for dense retrieval."""

from __future__ import annotations

import pytest

from scholarmind.indexing.backends.qdrant_store import QdrantStore
from scholarmind.indexing.embedder import FakeEmbedder
from scholarmind.indexing.schemas import Chunk
from scholarmind.retrieval.dense import DenseRetriever
from scholarmind.retrieval.errors import RetrievalError


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def store(embedder: FakeEmbedder, tmp_path) -> QdrantStore:
    return QdrantStore(
        vector_size=embedder.dim,
        storage_path=tmp_path / "qdrant_test",
    )


@pytest.fixture
def retriever(store: QdrantStore, embedder: FakeEmbedder) -> DenseRetriever:
    return DenseRetriever(store=store, embedder=embedder)


@pytest.fixture
def indexed_store(store: QdrantStore, embedder: FakeEmbedder) -> QdrantStore:
    """Store with 3 chunks pre-indexed."""
    chunks = [
        Chunk(
            chunk_id="c1",
            paper_id="paper-1",
            section_name="introduction",
            section_index=0,
            page_number=1,
            text="Transformers use self-attention mechanisms.",
            metadata={"paper_title": "Test Paper One"},
        ),
        Chunk(
            chunk_id="c2",
            paper_id="paper-1",
            section_name="method",
            section_index=1,
            page_number=3,
            text="We propose a novel architecture for NLP tasks.",
            metadata={"paper_title": "Test Paper One"},
        ),
        Chunk(
            chunk_id="c3",
            paper_id="paper-2",
            section_name="results",
            section_index=2,
            page_number=5,
            text="Results show improvement over baseline models.",
            metadata={"paper_title": "Test Paper Two"},
        ),
    ]
    vectors = embedder.encode([c.text for c in chunks])
    store.upsert(chunks=chunks, vectors=vectors)
    return store


def test_search_returns_chunks(indexed_store, embedder):
    """Dense search returns chunks with scores."""
    retriever = DenseRetriever(store=indexed_store, embedder=embedder)
    results = retriever.search("attention mechanism", top_k=3)
    assert len(results) > 0
    assert all(hasattr(r, "score") for r in results)
    assert all(hasattr(r, "text") for r in results)


def test_search_respects_top_k(indexed_store, embedder):
    """Dense search returns at most top_k results."""
    retriever = DenseRetriever(store=indexed_store, embedder=embedder)
    results = retriever.search("attention", top_k=1)
    assert len(results) <= 1


def test_search_filter_by_paper_id(indexed_store, embedder):
    """Dense search filters by paper_ids."""
    retriever = DenseRetriever(store=indexed_store, embedder=embedder)
    results = retriever.search("results", top_k=5, paper_ids=["paper-2"])
    assert results
    assert all(r.paper_id == "paper-2" for r in results)


def test_search_empty_query_raises(retriever):
    """Empty query raises RetrievalError."""
    with pytest.raises(RetrievalError, match="empty"):
        retriever.search("   ")


def test_search_no_results(retriever):
    """Search on empty store returns empty list."""
    results = retriever.search("anything", top_k=5)
    assert results == []


def test_chunks_have_citation_fields(indexed_store, embedder):
    """Retrieved chunks have all citation-relevant fields."""
    retriever = DenseRetriever(store=indexed_store, embedder=embedder)
    results = retriever.search("transformers", top_k=3)
    for chunk in results:
        assert chunk.chunk_id
        assert chunk.paper_id
        assert chunk.paper_title
        assert chunk.section_name
        assert isinstance(chunk.score, float)