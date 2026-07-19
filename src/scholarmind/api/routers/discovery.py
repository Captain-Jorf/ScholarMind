"""API router for paper discovery and download."""

# ruff: noqa: B008

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from loguru import logger

from scholarmind.api.dependencies import (
    get_discovery_service,
    get_downloader,
    get_paper_repository,
)
from scholarmind.discovery.schemas import (
    DownloadRequest,
    DownloadResponse,
    SearchRequest,
    SearchResponse,
)
from scholarmind.discovery.service import DiscoveryService
from scholarmind.ingestion.downloader import PDFDownloader
from scholarmind.ingestion.errors import DownloadError
from scholarmind.ingestion.storage.repository import PaperRepository

router = APIRouter(prefix="/discovery", tags=["discovery"])


@router.post("/search", response_model=SearchResponse)
def search_papers(
    body: SearchRequest,
    service: DiscoveryService = Depends(get_discovery_service),
    repo: PaperRepository = Depends(get_paper_repository),
) -> SearchResponse:
    """Search papers across multiple sources, dedup, and store results."""
    papers, raw_total = service.search(
        query=body.query,
        limit=body.limit,
        sources=body.sources,
    )
    for paper in papers:
        repo.add(paper)
    return SearchResponse(
        papers=papers,
        total=raw_total,
        deduplicated_count=len(papers),
    )


@router.post("/download", response_model=DownloadResponse)
def download_paper(
    body: DownloadRequest,
    downloader: PDFDownloader = Depends(get_downloader),
    repo: PaperRepository = Depends(get_paper_repository),
) -> DownloadResponse:
    """Download the PDF for a stored paper."""
    paper = repo.get(body.paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper {body.paper_id} not found",
        )
    try:
        path = downloader.download(paper)
    except DownloadError as exc:
        logger.warning(f"Download failed: {exc}")
        return DownloadResponse(
            paper_id=paper.id,
            status="failed",
            path=None,
            message=str(exc),
        )
    repo.update_local_path(paper.id, str(path))
    return DownloadResponse(
        paper_id=paper.id,
        status="downloaded",
        path=str(path),
        message="ok",
    )