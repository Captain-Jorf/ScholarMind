"""Shared FastAPI dependencies."""

from __future__ import annotations

from functools import lru_cache

from scholarmind.discovery.service import DiscoveryService
from scholarmind.indexing.embedder import FakeEmbedder, SentenceTransformerEmbedder
from scholarmind.indexing.service import IndexingService
from scholarmind.ingestion.downloader import PDFDownloader
from scholarmind.ingestion.storage.repository import PaperRepository
from scholarmind.ingestion.upload import UploadService
from scholarmind.parsing.service import ParsingService

# Set to True in tests via reset_dependencies_for_tests(use_fake_embedder=True).
_USE_FAKE_EMBEDDER = False


@lru_cache(maxsize=1)
def get_discovery_service() -> DiscoveryService:
    """Provide a shared DiscoveryService instance."""
    return DiscoveryService()


@lru_cache(maxsize=1)
def get_upload_service() -> UploadService:
    """Provide a shared UploadService instance."""
    return UploadService()


@lru_cache(maxsize=1)
def get_downloader() -> PDFDownloader:
    """Provide a shared PDFDownloader instance."""
    return PDFDownloader()


@lru_cache(maxsize=1)
def get_paper_repository() -> PaperRepository:
    """Provide a shared PaperRepository instance."""
    return PaperRepository()


@lru_cache(maxsize=1)
def get_parsing_service() -> ParsingService:
    """Provide a shared ParsingService instance."""
    return ParsingService()


@lru_cache(maxsize=1)
def get_indexing_service() -> IndexingService:
    """Provide a shared IndexingService instance."""
    if _USE_FAKE_EMBEDDER:
        return IndexingService(embedder=FakeEmbedder())
    return IndexingService(embedder=SentenceTransformerEmbedder())


def use_fake_embedder(enabled: bool = True) -> None:
    """Testing helper: switch the indexing service to a fake embedder."""
    global _USE_FAKE_EMBEDDER
    _USE_FAKE_EMBEDDER = enabled
    clear = getattr(get_indexing_service, "cache_clear", None)
    if clear is not None:
        clear()


def reset_dependencies_for_tests() -> None:
    """Testing helper: clear all lru_cache instances if present."""
    for fn in (
        get_discovery_service,
        get_upload_service,
        get_downloader,
        get_paper_repository,
        get_parsing_service,
        get_indexing_service,
    ):
        clear = getattr(fn, "cache_clear", None)
        if clear is not None:
            clear()