"""Retrieval router for dense search."""

# ruff: noqa: B008

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from scholarmind.retrieval.schemas import RetrievalRequest, RetrievalResult

router = APIRouter(prefix="/retrieval", tags=["retrieval"])


def _get_retrieval_service():
    """Placeholder, overridden by dependency injection."""
    raise NotImplementedError  # pragma: no cover


@router.post("/search", response_model=RetrievalResult)
def search_chunks(
    body: RetrievalRequest,
    service=Depends(_get_retrieval_service),
) -> RetrievalResult:
    """Dense retrieval over the indexed papers.

    Returns ranked chunks with similarity scores and metadata.
    Optionally filter by paper_ids.
    """
    try:
        return service.search(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc