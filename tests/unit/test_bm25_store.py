"""Unit tests for the BM25 sparse store."""

from __future__ import annotations

import pytest

from scholarmind.indexing.backends.bm25_store import BM25Store
from scholarmind.indexing.errors import SparseStoreError
from scholarmind.indexing.schemas import Chunk


def _chunk(paper_id: str, text: str, position: int = 0) -> Chunk:
    return Chunk(
        paper_id=paper_id,
        section_name="method",
        section_index=0,
        page_number=1,
        position=position,
        text=text,
    )


def test_upsert_and_count():
    store = BM25Store()
    store.upsert([_chunk("p1", "attention is all you need")])
    assert store.num_chunks() == 1
    assert store.num_papers() == 1


def test_delete_paper_removes_all_its_chunks():
    store = BM25Store()
    store.upsert(
        [
            _chunk("p1", "first", 0),
            _chunk("p1", "second", 1),
            _chunk("p2", "another", 0),
        ]
    )
    store.delete_paper("p1")
    remaining = store.all_chunks()
    assert len(remaining) == 1
    assert remaining[0].paper_id == "p2"


def test_survives_reload():
    store = BM25Store()
    store.upsert([_chunk("p1", "persisted chunk")])
    reloaded = BM25Store()
    assert reloaded.num_chunks() == 1


# ---------------------------------------------------------------------------
# Phase 4: search() tests
# ---------------------------------------------------------------------------


@pytest.fixture
def populated_store() -> BM25Store:
    """Store with 4 chunks across 2 papers."""
    store = BM25Store()
    chunks = [
        Chunk(
            paper_id="paper-1",
            section_name="introduction",
            page_number=1,
            text="Transformers use self-attention mechanisms for sequence modeling.",
            metadata={"paper_title": "Attention Paper"},
        ),
        Chunk(
            paper_id="paper-1",
            section_name="method",
            page_number=3,
            text="We propose a novel convolutional architecture for NLP tasks.",
            metadata={"paper_title": "Attention Paper"},
        ),
        Chunk(
            paper_id="paper-2",
            section_name="results",
            page_number=5,
            text="Results show significant improvement over baseline transformer models.",
            metadata={"paper_title": "Baseline Paper"},
        ),
        Chunk(
            paper_id="paper-2",
            section_name="conclusion",
            page_number=7,
            text="In conclusion deep learning methods outperform traditional approaches.",
            metadata={"paper_title": "Baseline Paper"},
        ),
    ]
    store.upsert(chunks)
    return store


def test_search_returns_ranked_results(populated_store: BM25Store):
    """BM25 search returns chunks sorted by descending score."""
    results = populated_store.search("transformer attention", top_k=3)
    assert len(results) > 0
    scores = [score for _, score in results]
    assert scores == sorted(scores, reverse=True)


def test_search_returns_chunk_and_score_tuples(populated_store: BM25Store):
    """Each result is a (Chunk, float) tuple."""
    results = populated_store.search("attention", top_k=2)
    for chunk, score in results:
        assert isinstance(chunk, Chunk)
        assert isinstance(score, float)
        assert score > 0.0


def test_search_respects_top_k(populated_store: BM25Store):
    """Search returns at most top_k results."""
    results = populated_store.search("models", top_k=1)
    assert len(results) <= 1


def test_search_filter_by_paper_ids(populated_store: BM25Store):
    """Search filters by paper_ids."""
    results = populated_store.search("models", top_k=5, paper_ids=["paper-2"])
    assert results
    for chunk, _ in results:
        assert chunk.paper_id == "paper-2"


def test_search_empty_query_raises(populated_store: BM25Store):
    """Empty query raises SparseStoreError."""
    with pytest.raises(SparseStoreError, match="empty"):
        populated_store.search("   ")


def test_search_empty_store():
    """Search on empty store returns empty list."""
    store = BM25Store()
    results = store.search("anything", top_k=5)
    assert results == []


def test_search_no_matching_tokens(populated_store: BM25Store):
    """Query with no matching tokens returns empty list."""
    results = populated_store.search("xyzzyplugh", top_k=5)
    assert results == []


def test_search_top_k_zero(populated_store: BM25Store):
    """top_k=0 returns empty list."""
    results = populated_store.search("attention", top_k=0)
    assert results == []


def test_search_after_delete(populated_store: BM25Store):
    """After deleting a paper, its chunks no longer appear."""
    populated_store.delete_paper("paper-1")
    results = populated_store.search("attention transformer", top_k=5)
    for chunk, _ in results:
        assert chunk.paper_id != "paper-1"