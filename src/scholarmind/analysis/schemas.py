"""Request/response schemas for analysis endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field

from scholarmind.retrieval.schemas import Citation


class QARequest(BaseModel):
    """Request body for grounded question answering."""

    question: str = Field(..., min_length=1)
    paper_ids: list[str] | None = None
    top_k: int = Field(default=5, ge=1, le=20)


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


class SectionSummaryRequest(BaseModel):
    """Request body for section-level summarization."""

    paper_id: str = Field(..., min_length=1)
    section_name: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


class SummaryResponse(BaseModel):
    """Full summary response returned by the API."""

    summary: str
    citations: list[Citation]
    weak_context: bool = False