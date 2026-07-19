"""Shared FastAPI dependencies."""

from __future__ import annotations

from functools import lru_cache

from scholarmind.discovery.service import DiscoveryService
from scholarmind.ingestion.downloader import PDFDownloader
from scholarmind.ingestion.storage.repository import PaperRepository
from scholarmind.ingestion.upload import UploadService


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


def reset_dependencies_for_tests() -> None:
    """Testing helper: clear all lru_cache instances."""
    get_discovery_service.cache_clear()
    get_upload_service.cache_clear()
    get_downloader.cache_clear()
    get_paper_repository.cache_clear()