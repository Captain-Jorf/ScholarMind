"""API router for vector + BM25 indexing."""

# ruff: noqa: B008

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from scholarmind.api.dependencies import (
    get_indexing_service,
    get_paper_repository,
)
from scholarmind.indexing.schemas import IndexStats
from scholarmind.indexing.service import IndexingService
from scholarmind.ingestion.storage.repository import PaperRepository
from scholarmind.parsing.storage import load_parsed

router = APIRouter(prefix="/indexing", tags=["indexing"])


@router.post("/index/{paper_id}")
def index_paper(
    paper_id: str,
    service: IndexingService = Depends(get_indexing_service),
    repo: PaperRepository = Depends(get_paper_repository),
) -> dict:
    """Index a previously parsed paper into the vector and sparse stores."""
    parsed = load_parsed(paper_id)
    if parsed is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No parsed data for paper {paper_id}. Parse it first.",
        )
    # Try to fetch paper title for citation grounding
    paper_title = None
    try:
        paper = repo.get(paper_id)
        if paper:
            paper_title = paper.title
    except Exception:
        paper_title = None
    chunks = service.index_paper(parsed, paper_title=paper_title)
    return {
        "paper_id": paper_id,
        "num_chunks": len(chunks),
        "status": "indexed",
    }


@router.delete("/{paper_id}")
def delete_from_index(
    paper_id: str,
    service: IndexingService = Depends(get_indexing_service),
) -> dict:
    """Remove all chunks of a paper from the hybrid index."""
    service.delete_paper(paper_id)
    return {"paper_id": paper_id, "status": "removed"}


@router.get("/stats", response_model=IndexStats)
def stats(
    service: IndexingService = Depends(get_indexing_service),
) -> IndexStats:
    """Return basic statistics about the index."""
    return service.stats()