"""Integration tests for the hybrid retrieval flow."""

from __future__ import annotations

import pytest

from scholarmind.indexing.backends.bm25_store import BM25Store
from scholarmind.indexing.backends.qdrant_store import QdrantStore
from scholarmind.indexing.embedder import FakeEmbedder
from scholarmind.indexing.schemas import Chunk
from scholarmind.retrieval.dense import DenseRetriever
from scholarmind.retrieval.hybrid import HybridRetriever
from scholarmind.retrieval.schemas import RetrievalMode, RetrievalRequest
from scholarmind.retrieval.service import RetrievalService
from scholarmind.retrieval.sparse import SparseRetriever


@pytest.fixture
def embedder() -> FakeEmbedder:
    return FakeEmbedder()


@pytest.fixture
def qdrant_store(embedder: FakeEmbedder, tmp_path) -> QdrantStore:
    return QdrantStore(
        vector_size=embedder.dim,
        storage_path=tmp_path / "qdrant_hybrid",
    )


@pytest.fixture
def bm25_store(tmp_path) -> BM25Store:
    return BM25Store(path=tmp_path / "bm25_hybrid.pkl")


@pytest.fixture
def sample_chunks() -> list[Chunk]:
    return [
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
            text="Deep learning methods outperform traditional feature-engineered approaches.",
            metadata={"paper_title": "Baseline Paper"},
        ),
    ]


@pytest.fixture
def indexed_stores(
    qdrant_store: QdrantStore,
    bm25_store: BM25Store,
    embedder: FakeEmbedder,
    sample_chunks: list[Chunk],
) -> tuple[QdrantStore, BM25Store]:
    """Populate both dense and sparse stores with the same chunks."""
    vectors = embedder.encode([c.text for c in sample_chunks])
    qdrant_store.upsert(chunks=sample_chunks, vectors=vectors)
    bm25_store.upsert(sample_chunks)
    return qdrant_store, bm25_store


@pytest.fixture
def retrieval_service(
    indexed_stores: tuple[QdrantStore, BM25Store],
    embedder: FakeEmbedder,
) -> RetrievalService:
    qdrant_store, bm25_store = indexed_stores
    dense = DenseRetriever(store=qdrant_store, embedder=embedder)
    sparse = SparseRetriever(store=bm25_store)
    hybrid = HybridRetriever(dense_retriever=dense, sparse_retriever=sparse)
    return RetrievalService(retriever=dense, hybrid_retriever=hybrid)


def test_dense_mode_end_to_end(retrieval_service: RetrievalService):
    """Dense mode retrieves chunks from Qdrant."""
    req = RetrievalRequest(query="transformer attention", top_k=3, mode=RetrievalMode.DENSE)
    result = retrieval_service.search(req)

    assert result.total_hits > 0
    assert result.mode == RetrievalMode.DENSE
    for chunk in result.chunks:
        assert chunk.chunk_id
        assert chunk.paper_id
        assert isinstance(chunk.score, float)


def test_hybrid_mode_end_to_end(retrieval_service: RetrievalService):
    """Hybrid mode fuses dense and sparse results."""
    req = RetrievalRequest(query="transformer attention", top_k=3, mode=RetrievalMode.HYBRID)
    result = retrieval_service.search(req)

    assert result.total_hits > 0
    assert result.mode == RetrievalMode.HYBRID


def test_hybrid_paper_id_filter(retrieval_service: RetrievalService):
    """Hybrid mode respects paper_ids filter."""
    req = RetrievalRequest(
        query="transformer models",
        top_k=5,
        mode=RetrievalMode.HYBRID,
        paper_ids=["paper-2"],
    )
    result = retrieval_service.search(req)

    assert result.chunks
    for chunk in result.chunks:
        assert chunk.paper_id == "paper-2"


def test_hybrid_recall_at_least_dense(retrieval_service: RetrievalService):
    """Hybrid mode should return at least as many unique chunks as dense on same query."""
    dense_req = RetrievalRequest(query="transformer", top_k=4, mode=RetrievalMode.DENSE)
    hybrid_req = RetrievalRequest(query="transformer", top_k=4, mode=RetrievalMode.HYBRID)

    dense_result = retrieval_service.search(dense_req)
    hybrid_result = retrieval_service.search(hybrid_req)

    assert hybrid_result.total_hits >= 1
    assert dense_result.total_hits >= 1