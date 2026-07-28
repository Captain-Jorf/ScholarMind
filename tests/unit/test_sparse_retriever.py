"""Unit tests for SparseRetriever."""

from __future__ import annotations

import pytest

from scholarmind.indexing.backends.bm25_store import BM25Store
from scholarmind.indexing.schemas import Chunk
from scholarmind.retrieval.errors import RetrievalError
from scholarmind.retrieval.sparse import SparseRetriever


@pytest.fixture
def store(tmp_path) -> BM25Store:
    s = BM25Store(path=tmp_path / "bm25_sparse.pkl")
    chunks = [
        Chunk(
            paper_id="paper-1",
            section_name="introduction",
            page_number=1,
            text="Transformers use self-attention mechanisms for sequence modeling.",
            metadata={"paper_title": "Attention Paper"},
        ),
        Chunk(
            paper_id="paper-2",
            section_name="results",
            page_number=5,
            text="Results show improvement over baseline transformer models.",
            metadata={"paper_title": "Baseline Paper"},
        ),
    ]
    s.upsert(chunks)
    return s


@pytest.fixture
def retriever(store: BM25Store) -> SparseRetriever:
    return SparseRetriever(store=store)


def test_search_returns_retrieval_chunks(retriever: SparseRetriever):
    """Sparse search returns RetrievalChunk objects."""
    results = retriever.search("attention", top_k=3)
    assert len(results) > 0
    for r in results:
        assert r.chunk_id
        assert r.paper_id
        assert r.paper_title
        assert r.section_name
        assert isinstance(r.score, float)


def test_search_respects_top_k(retriever: SparseRetriever):
    """Sparse search returns at most top_k results."""
    results = retriever.search("transformer models", top_k=1)
    assert len(results) <= 1


def test_search_filter_by_paper_ids(retriever: SparseRetriever):
    """Sparse search filters by paper_ids."""
    results = retriever.search("transformer", top_k=5, paper_ids=["paper-2"])
    assert results
    assert all(r.paper_id == "paper-2" for r in results)


def test_search_empty_query_raises(retriever: SparseRetriever):
    """Empty query raises RetrievalError."""
    with pytest.raises(RetrievalError, match="empty"):
        retriever.search("   ")


def test_paper_title_from_metadata(retriever: SparseRetriever):
    """Paper title is extracted from chunk metadata."""
    results = retriever.search("attention", top_k=1)
    assert results
    assert results[0].paper_title == "Attention Paper"


def test_sorted_by_descending_score(retriever: SparseRetriever):
    """Results are sorted by descending score."""
    results = retriever.search("transformer attention models", top_k=5)
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)