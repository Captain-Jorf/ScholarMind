"""Retrieval router for dense and hybrid search."""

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
    """Retrieval over the indexed papers.

    Modes:
      - dense: Qdrant cosine similarity only.
      - hybrid: Reciprocal Rank Fusion over dense + BM25.

    Returns ranked chunks with scores and metadata.
    Optionally filter by paper_ids.
    """
    try:
        return service.search(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc