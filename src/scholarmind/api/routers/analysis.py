"""Analysis router for QA and summarization."""

# ruff: noqa: B008

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from scholarmind.analysis.schemas import (
    QARequest,
    QAResponse,
    SectionSummaryRequest,
    SummaryRequest,
    SummaryResponse,
)

router = APIRouter(prefix="/analysis", tags=["analysis"])


def _get_analysis_service():
    """Placeholder, overridden by dependency injection."""
    raise NotImplementedError  # pragma: no cover


@router.post("/qa", response_model=QAResponse)
def question_answer(
    body: QARequest,
    service=Depends(_get_analysis_service),
) -> QAResponse:
    """Grounded question answering over indexed papers.

    Returns an answer with citations in [PaperTitle, section, p.N] format.
    If context is insufficient, returns a weak-context response.
    """
    try:
        return service.qa(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/summarize", response_model=SummaryResponse)
def summarize_papers(
    body: SummaryRequest,
    service=Depends(_get_analysis_service),
) -> SummaryResponse:
    """Generate a grounded summary of indexed papers.

    Optionally filter by paper_ids. If empty, searches entire library.
    """
    try:
        return service.summarize(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/summarize-section", response_model=SummaryResponse)
def summarize_section(
    body: SectionSummaryRequest,
    service=Depends(_get_analysis_service),
) -> SummaryResponse:
    """Generate a grounded summary of a specific paper section.

    Filters chunks to the requested section_name for focused output.
    """
    try:
        return service.summarize_section(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc