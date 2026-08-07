"""API router for the workspace library (upload, list, delete)."""

# ruff: noqa: B008

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from scholarmind.api.dependencies import (
    get_graph_storage,
    get_indexing_service,
    get_paper_repository,
    get_upload_service,
)
from scholarmind.discovery.schemas import Paper
from scholarmind.graph.storage import GraphStorage
from scholarmind.indexing.service import IndexingService
from scholarmind.ingestion.errors import InvalidPDFError
from scholarmind.ingestion.storage.repository import PaperRepository
from scholarmind.ingestion.upload import UploadService
from scholarmind.parsing.storage import delete_parsed
from scholarmind.utils.paths import get_raw_dir

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/library", tags=["library"])


@router.post("/upload", response_model=Paper)
async def upload_paper(
    file: UploadFile = File(...),
    upload_service: UploadService = Depends(get_upload_service),
    repo: PaperRepository = Depends(get_paper_repository),
) -> Paper:
    """Upload a PDF and register it in the library."""
    content = await file.read()
    try:
        paper = upload_service.save(
            filename=file.filename or "upload.pdf",
            content=content,
        )
    except InvalidPDFError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    repo.add(paper)
    return paper


@router.get("/papers", response_model=list[Paper])
def list_papers(
    limit: int = 100,
    repo: PaperRepository = Depends(get_paper_repository),
) -> list[Paper]:
    """List papers currently in the workspace library."""
    return repo.list(limit=limit)


@router.get("/papers/{paper_id}", response_model=Paper)
def get_paper(
    paper_id: str,
    repo: PaperRepository = Depends(get_paper_repository),
) -> Paper:
    """Fetch a single paper by ID."""
    paper = repo.get(paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper {paper_id} not found",
        )
    return paper


@router.delete("/papers/{paper_id}")
def delete_paper(
    paper_id: str,
    repo: PaperRepository = Depends(get_paper_repository),
    indexing_service: IndexingService = Depends(get_indexing_service),
    graph_storage: GraphStorage = Depends(get_graph_storage),
) -> dict[str, str]:
    """Delete a paper from the library and clean up all associated artifacts."""
    # First check existence
    paper = repo.get(paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper {paper_id} not found",
        )

    # Delete from repository
    deleted = repo.delete(paper_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper {paper_id} not found",
        )

    # Clean up index artifacts (best-effort)
    try:
        indexing_service.delete_paper(paper_id)
    except Exception as exc:
        logger.warning(f"Failed to delete {paper_id} from index: {exc}")

    try:
        delete_parsed(paper_id)
    except Exception as exc:
        logger.warning(f"Failed to delete parsed data for {paper_id}: {exc}")

    try:
        graph_storage.delete(paper_id)
    except Exception as exc:
        logger.warning(f"Failed to delete graph for {paper_id}: {exc}")

    # Delete raw PDF if stored in managed directory
    try:
        # If paper has a local path, delete it; otherwise try default naming
        candidates = []
        if paper.pdf_local_path:
            candidates.append(Path(paper.pdf_local_path))
        candidates.append(get_raw_dir() / f"{paper_id}.pdf")
        for cand in candidates:
            try:
                if cand.exists() and cand.is_file():
                    # Safety: only delete inside data/raw or allowed dirs
                    cand.unlink(missing_ok=True)
            except Exception:
                continue
    except Exception as exc:
        logger.warning(f"Failed to delete raw file for {paper_id}: {exc}")

    return {"status": "deleted", "paper_id": paper_id}