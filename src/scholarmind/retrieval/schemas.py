"""Schemas for retrieval results."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class RetrievalMode(str, Enum):
    """Retrieval strategy selector."""

    DENSE = "dense"
    HYBRID = "hybrid"
    GRAPH = "graph"
    HYBRID_GRAPH = "hybrid_graph"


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
    """Request for retrieval search."""

    query: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)
    paper_ids: list[str] | None = None
    mode: RetrievalMode = Field(default=RetrievalMode.DENSE)


class RetrievalResult(BaseModel):
    """Retrieval response."""

    query: str
    top_k: int
    paper_ids: list[str] | None = None
    mode: RetrievalMode = RetrievalMode.DENSE
    total_hits: int
    chunks: list[RetrievalChunk]
