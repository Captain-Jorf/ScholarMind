"""API router for PDF parsing."""

# ruff: noqa: B008

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from scholarmind.api.dependencies import get_paper_repository, get_parsing_service
from scholarmind.ingestion.storage.repository import PaperRepository
from scholarmind.parsing.errors import EmptyPDFError, UnreadablePDFError
from scholarmind.parsing.schemas import ParsedPaper
from scholarmind.parsing.service import ParsingService
from scholarmind.parsing.storage import load_parsed

router = APIRouter(prefix="/parsing", tags=["parsing"])


@router.post("/parse/{paper_id}")
def parse_paper(
    paper_id: str,
    service: ParsingService = Depends(get_parsing_service),
    repo: PaperRepository = Depends(get_paper_repository),
) -> dict:
    """Parse the PDF associated with a stored paper."""
    paper = repo.get(paper_id)
    if paper is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Paper {paper_id} not found",
        )
    if not paper.pdf_local_path:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Paper {paper_id} has no local PDF (download or upload first)",
        )
    try:
        parsed = service.parse(paper_id, Path(paper.pdf_local_path))
    except (UnreadablePDFError, EmptyPDFError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    return {
        "paper_id": paper_id,
        "num_pages": parsed.num_pages,
        "num_sections": len(parsed.sections),
        "backend": parsed.parser_backend,
        "status": "parsed",
        "quality_flags": parsed.quality_flags,
    }


@router.get("/{paper_id}", response_model=ParsedPaper)
def get_parsed(paper_id: str) -> ParsedPaper:
    """Return the previously parsed representation for a paper."""
    parsed = load_parsed(paper_id)
    if parsed is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No parsed data for paper {paper_id}",
        )
    return parsed