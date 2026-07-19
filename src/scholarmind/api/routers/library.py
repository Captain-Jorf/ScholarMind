"""API router for the workspace library (upload, list, delete)."""

# ruff: noqa: B008

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status

from scholarmind.api.dependencies import get_paper_repository, get_upload_service
from scholarmind.discovery.schemas import Paper
from scholarmind.ingestion.errors import InvalidPDFError
from scholarmind.ingestion.storage.repository import PaperRepository
from scholarmind.ingestion.upload import UploadService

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
) -> dict[str, str]:
    """Delete a paper from the library."""
    deleted = repo.delete(paper_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper {paper_id} not found",
        )
    return {"status": "deleted", "paper_id": paper_id}