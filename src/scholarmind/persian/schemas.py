"""Schemas for Persian explanation flows."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from scholarmind.retrieval.schemas import Citation, RetrievalMode

PersianExplanationStyle = Literal["summary", "detailed", "bilingual"]


class PersianExplanationRequest(BaseModel):
    """Request body for grounded Persian explanation."""

    question: str = Field(..., min_length=1)
    paper_ids: list[str] | None = None
    top_k: int = Field(default=5, ge=1, le=20)
    style: PersianExplanationStyle = "summary"
    retrieval_mode: RetrievalMode = RetrievalMode.DENSE


class PersianSummaryRequest(BaseModel):
    """Request body for grounded Persian summarization (no question needed)."""

    paper_ids: list[str] | None = None
    top_k: int = Field(default=10, ge=1, le=20)
    style: PersianExplanationStyle = "summary"
    retrieval_mode: RetrievalMode = RetrievalMode.DENSE


class PersianExplanationResponse(BaseModel):
    """Grounded Persian explanation returned by the API."""

    question: str
    style: PersianExplanationStyle = "summary"
    explanation: str
    citations: list[Citation]
    weak_context: bool = False


class PersianSummaryResponse(BaseModel):
    """Grounded Persian summary response."""

    summary: str = Field(..., description="Persian summary")
    explanation: str = Field(..., description="Alias for summary for backwards compat")
    citations: list[Citation]
    weak_context: bool = False
    style: PersianExplanationStyle = "summary"