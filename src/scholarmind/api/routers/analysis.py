"""Analysis router for QA, summarization, Persian explanation, comparison, and code generation."""

# ruff: noqa: B008

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from scholarmind.analysis.schemas import (
    CompareRequest,
    CompareResponse,
    QARequest,
    QAResponse,
    SectionSummaryRequest,
    SummaryRequest,
    SummaryResponse,
)
from scholarmind.codegen.schemas import CodeGenRequest, CodeGenResponse
from scholarmind.persian.schemas import (
    PersianExplanationRequest,
    PersianExplanationResponse,
    PersianSummaryRequest,
    PersianSummaryResponse,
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


@router.post("/explain-persian", response_model=PersianExplanationResponse)
def explain_persian(
    body: PersianExplanationRequest,
    service=Depends(_get_analysis_service),
) -> PersianExplanationResponse:
    """Generate a grounded Persian explanation of indexed papers.

    Supports three styles: summary, detailed, bilingual.
    Citation markers remain in English for traceability.
    """
    try:
        return service.explain_persian(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/summarize-persian", response_model=PersianSummaryResponse)
def summarize_persian(
    body: PersianSummaryRequest,
    service=Depends(_get_analysis_service),
) -> PersianSummaryResponse:
    """Generate a grounded Persian summary without requiring a question.

    Uses broad retrieval query and Persian prompts. This endpoint specifically
    addresses 'فارسی خلاصه کن' use-case.
    """
    try:
        return service.summarize_persian(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/compare", response_model=CompareResponse)
def compare_papers(
    body: CompareRequest,
    service=Depends(_get_analysis_service),
) -> CompareResponse:
    """Structured comparison of two papers on specified aspects.

    Default aspects: method, results, contribution.
    Returns per-aspect summaries with per-side citations and weak flags.
    """
    try:
        return service.compare(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/generate-code", response_model=CodeGenResponse)
def generate_code(
    body: CodeGenRequest,
    service=Depends(_get_analysis_service),
) -> CodeGenResponse:
    """Generate grounded Python code from paper methods.

    Prefers method-related sections. Supports skeleton, runnable, pseudocode styles.
    Returns generated code with citations to source chunks.
    """
    try:
        return service.generate_code(body)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc