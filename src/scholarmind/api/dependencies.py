"""Dependency factories for FastAPI injection."""

from __future__ import annotations

from functools import lru_cache

from scholarmind.analysis.llm_provider import BaseLLMProvider, build_llm_provider
from scholarmind.analysis.service import AnalysisService
from scholarmind.config import Settings
from scholarmind.config import get_settings as load_settings
from scholarmind.discovery.service import DiscoveryService
from scholarmind.graph.query import GraphQueryService
from scholarmind.graph.service import GraphService
from scholarmind.graph.storage import GraphStorage
from scholarmind.indexing.backends.bm25_store import BM25Store
from scholarmind.indexing.backends.qdrant_store import QdrantStore
from scholarmind.indexing.chunker import SectionAwareChunker
from scholarmind.indexing.embedder import (
    BaseEmbedder,
    FakeEmbedder,
    SentenceTransformerEmbedder,
)
from scholarmind.indexing.service import IndexingService
from scholarmind.ingestion.downloader import PDFDownloader
from scholarmind.ingestion.storage.repository import PaperRepository
from scholarmind.ingestion.upload import UploadService
from scholarmind.orchestration.service import OrchestrationService
from scholarmind.orchestration.storage import WorkflowStorage
from scholarmind.orchestration.workflows import AnalysisWorkflow, PaperProcessWorkflow
from scholarmind.parsing.service import ParsingService
from scholarmind.retrieval.dense import DenseRetriever
from scholarmind.retrieval.graph import GraphRetriever
from scholarmind.retrieval.hybrid import HybridRetriever
from scholarmind.retrieval.reranker import RerankerHook
from scholarmind.retrieval.service import RetrievalService
from scholarmind.retrieval.sparse import SparseRetriever

_USE_FAKE_EMBEDDER: bool = False
_QDRANT_STORE_INSTANCE: QdrantStore | None = None


def use_fake_embedder(flag: bool = True) -> None:
    """Toggle the global fake-embedder flag (used by tests)."""
    global _USE_FAKE_EMBEDDER  # noqa: PLW0603
    _USE_FAKE_EMBEDDER = flag


@lru_cache
def get_settings() -> Settings:
    """Cached application settings."""
    return load_settings()


@lru_cache
def get_embedder() -> BaseEmbedder:
    """Build the embedding model with offline fallback."""
    import os

    from loguru import logger

    # Check explicit flag or env var
    if _USE_FAKE_EMBEDDER or os.getenv("USE_FAKE_EMBEDDER", "").lower() in ("1", "true", "yes"):
        logger.info("Using FakeEmbedder (forced by flag or env)")
        return FakeEmbedder()

    # Try real embedder, fallback to fake on any failure (offline, no internet, etc)
    try:
        embedder = SentenceTransformerEmbedder()
        # Trigger load to verify model available (dim property loads)
        _dim = embedder.dim
        logger.info(f"Using real embedder {embedder.name} dim={_dim}")
        return embedder
    except Exception as exc:
        logger.warning(f"Failed to load real embedder, falling back to FakeEmbedder: {exc}")
        return FakeEmbedder()


@lru_cache
def get_qdrant_store() -> QdrantStore:
    """Build the Qdrant vector store."""
    global _QDRANT_STORE_INSTANCE  # noqa: PLW0603

    if _QDRANT_STORE_INSTANCE is None:
        embedder = get_embedder()
        _QDRANT_STORE_INSTANCE = QdrantStore(vector_size=embedder.dim)

    return _QDRANT_STORE_INSTANCE


@lru_cache
def get_bm25_store() -> BM25Store:
    """Build the BM25 sparse store."""
    return BM25Store()


@lru_cache
def get_chunker() -> SectionAwareChunker:
    """Build the section-aware chunker."""
    return SectionAwareChunker()


@lru_cache
def get_paper_repository() -> PaperRepository:
    """Build the paper repository."""
    return PaperRepository()


@lru_cache
def get_discovery_service() -> DiscoveryService:
    """Build the discovery service."""
    return DiscoveryService()


@lru_cache
def get_downloader() -> PDFDownloader:
    """Build the PDF downloader."""
    return PDFDownloader()


@lru_cache
def get_upload_service() -> UploadService:
    """Build the upload service."""
    return UploadService()


@lru_cache
def get_parsing_service() -> ParsingService:
    """Build the parsing service."""
    return ParsingService()


@lru_cache
def get_indexing_service() -> IndexingService:
    """Build the indexing service."""
    return IndexingService(
        chunker=get_chunker(),
        embedder=get_embedder(),
        vector_store=get_qdrant_store(),
        sparse_store=get_bm25_store(),
    )


@lru_cache
def get_llm_provider() -> BaseLLMProvider:
    """Build the LLM provider."""
    return build_llm_provider()


@lru_cache
def get_sparse_retriever() -> SparseRetriever:
    """Build the sparse retriever."""
    return SparseRetriever(store=get_bm25_store())


@lru_cache
def get_hybrid_retriever() -> HybridRetriever:
    """Build the hybrid retriever."""
    dense = DenseRetriever(store=get_qdrant_store(), embedder=get_embedder())
    sparse = get_sparse_retriever()
    return HybridRetriever(dense_retriever=dense, sparse_retriever=sparse)


@lru_cache
def get_reranker() -> RerankerHook:
    """Build the reranker hook."""
    return RerankerHook()


@lru_cache
def get_graph_storage() -> GraphStorage:
    """Build the graph storage."""
    return GraphStorage()


@lru_cache
def get_graph_service() -> GraphService:
    """Build the graph service."""
    return GraphService(storage=get_graph_storage())


@lru_cache
def get_graph_query_service() -> GraphQueryService:
    """Build the graph query service."""
    return GraphQueryService(storage=get_graph_storage())


@lru_cache
def get_graph_retriever() -> GraphRetriever:
    """Build the graph-augmented retriever."""
    dense = DenseRetriever(store=get_qdrant_store(), embedder=get_embedder())
    return GraphRetriever(
        graph_query_service=get_graph_query_service(),
        dense_retriever=dense,
    )


@lru_cache
def get_retrieval_service() -> RetrievalService:
    """Build the retrieval service with hybrid and graph support."""
    dense = DenseRetriever(store=get_qdrant_store(), embedder=get_embedder())
    return RetrievalService(
        retriever=dense,
        hybrid_retriever=get_hybrid_retriever(),
        reranker=get_reranker(),
        graph_retriever=get_graph_retriever(),
    )


@lru_cache
def get_analysis_service() -> AnalysisService:
    """Build the analysis service."""
    return AnalysisService(
        retrieval_service=get_retrieval_service(),
        llm=get_llm_provider(),
    )


# ── Orchestration wiring (Phase 7) ─────────────────────────


@lru_cache
def get_workflow_storage() -> WorkflowStorage:
    """Build the workflow storage layer."""
    return WorkflowStorage()


@lru_cache
def get_paper_process_workflow() -> PaperProcessWorkflow:
    """Build the paper-process workflow runner."""
    return PaperProcessWorkflow(
        storage=get_workflow_storage(),
        paper_repository=get_paper_repository(),
        parsing_service=get_parsing_service(),
        indexing_service=get_indexing_service(),
        graph_service=get_graph_service(),
    )


@lru_cache
def get_analysis_workflow() -> AnalysisWorkflow:
    """Build the analysis workflow runner."""
    return AnalysisWorkflow(
        storage=get_workflow_storage(),
        analysis_service=get_analysis_service(),
    )


@lru_cache
def get_orchestration_service() -> OrchestrationService:
    """Build the orchestration service with wired runners."""
    service = OrchestrationService(storage=get_workflow_storage())
    service.set_paper_process_runner(get_paper_process_workflow().run)
    service.set_analysis_runner(get_analysis_workflow().run)
    return service


_ALL_CACHED = [
    get_settings,
    get_embedder,
    get_qdrant_store,
    get_bm25_store,
    get_chunker,
    get_paper_repository,
    get_discovery_service,
    get_downloader,
    get_upload_service,
    get_parsing_service,
    get_indexing_service,
    get_llm_provider,
    get_sparse_retriever,
    get_hybrid_retriever,
    get_reranker,
    get_graph_storage,
    get_graph_service,
    get_graph_query_service,
    get_graph_retriever,
    get_retrieval_service,
    get_analysis_service,
    get_workflow_storage,
    get_paper_process_workflow,
    get_analysis_workflow,
    get_orchestration_service,
]


def reset_dependencies_for_tests() -> None:
    """Clear all dependency caches and close file-backed stores."""
    global _QDRANT_STORE_INSTANCE  # noqa: PLW0603

    if _QDRANT_STORE_INSTANCE is not None:
        _QDRANT_STORE_INSTANCE.close()
        _QDRANT_STORE_INSTANCE = None

    for fn in _ALL_CACHED:
        fn.cache_clear()

    load_settings.cache_clear()
