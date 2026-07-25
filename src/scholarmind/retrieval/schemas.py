"""Schemas for dense retrieval results."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Citation(BaseModel):
    """Structured citation for grounded responses."""

    model_config = ConfigDict(extra="ignore")

    chunk_id: str = Field(..., min_length=1)
    paper_id: str = Field(..., min_length=1)
    paper_title: str = Field(..., min_length=1)
    section_name: str = Field(..., min_length=1)
    page_number: int | None = Field(default=None, ge=1)


class RetrievalChunk(BaseModel):
    """Single retrieved chunk with metadata."""

    model_config = ConfigDict(extra="ignore")

    chunk_id: str = Field(..., min_length=1)
    paper_id: str = Field(..., min_length=1)
    paper_title: str = Field(..., min_length=1)
    section_name: str = Field(..., min_length=1)
    page_number: int | None = Field(default=None, ge=1)
    text: str = Field(..., min_length=1)
    score: float


class RetrievalRequest(BaseModel):
    """Request for dense retrieval."""

    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    paper_ids: list[str] | None = None


class RetrievalResult(BaseModel):
    """Dense retrieval response."""

    query: str
    top_k: int
    paper_ids: list[str] | None = None
    total_hits: int
    chunks: list[RetrievalChunk]