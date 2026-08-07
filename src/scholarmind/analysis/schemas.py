"""Request/response schemas for analysis endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field

from scholarmind.retrieval.schemas import Citation, RetrievalMode

DEFAULT_COMPARE_ASPECTS = ["method", "results", "contribution"]


class QARequest(BaseModel):
    """Request body for grounded question answering."""

    question: str = Field(..., min_length=1)
    paper_ids: list[str] | None = None
    top_k: int = Field(default=5, ge=1, le=20)
    retrieval_mode: RetrievalMode = RetrievalMode.DENSE


class GroundedAnswer(BaseModel):
    """A single grounded answer with citations."""

    answer: str
    citations: list[Citation]
    weak_context: bool = False


class QAResponse(BaseModel):
    """Full QA response returned by the API."""

    question: str
    answer: str
    citations: list[Citation]
    weak_context: bool = False


class SummaryRequest(BaseModel):
    """Request body for paper summarization."""

    paper_ids: list[str] | None = None
    top_k: int = Field(default=10, ge=1, le=20)
    retrieval_mode: RetrievalMode = RetrievalMode.DENSE


class SectionSummaryRequest(BaseModel):
    """Request body for section-level summarization."""

    paper_id: str = Field(..., min_length=1)
    section_name: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    retrieval_mode: RetrievalMode = RetrievalMode.DENSE


class SummaryResponse(BaseModel):
    """Full summary response returned by the API."""

    summary: str
    citations: list[Citation]
    weak_context: bool = False


class CompareRequest(BaseModel):
    """Request body for structured comparison between two papers."""

    paper_id_a: str = Field(..., min_length=1)
    paper_id_b: str = Field(..., min_length=1)
    aspects: list[str] = Field(
        default_factory=lambda: DEFAULT_COMPARE_ASPECTS.copy(),
        min_length=1,
        max_length=10,
    )
    top_k: int = Field(default=3, ge=1, le=10)
    retrieval_mode: RetrievalMode = RetrievalMode.HYBRID


class ComparedAspect(BaseModel):
    """Structured comparison result for one aspect."""

    aspect: str = Field(..., min_length=1)
    summary_a: str
    summary_b: str
    differences: str
    citations_a: list[Citation]
    citations_b: list[Citation]
    weak_a: bool = False
    weak_b: bool = False


class CompareResponse(BaseModel):
    """Full comparison response returned by the API."""

    paper_id_a: str
    paper_id_b: str
    aspects: list[ComparedAspect]