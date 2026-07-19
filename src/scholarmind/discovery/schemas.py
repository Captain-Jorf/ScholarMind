"""Data schemas for paper discovery and library management."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class PaperSource(str, Enum):
    """Supported paper discovery sources."""

    ARXIV = "arxiv"
    OPENALEX = "openalex"
    SEMANTIC_SCHOLAR = "semantic_scholar"
    UPLOAD = "upload"


class PaperStatus(str, Enum):
    """Lifecycle status of a paper in the workspace."""

    DISCOVERED = "discovered"
    DOWNLOADED = "downloaded"
    UPLOADED = "uploaded"
    FAILED = "failed"


class Paper(BaseModel):
    """Unified paper representation across all sources."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    source: PaperSource
    source_id: str = ""
    doi: str | None = None
    arxiv_id: str | None = None
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    venue: str | None = None
    abstract: str = ""
    citation_count: int | None = None
    url_landing: str = ""
    url_pdf: str | None = None
    is_open_access: bool = False
    pdf_local_path: str | None = None
    status: PaperStatus = PaperStatus.DISCOVERED
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class SearchRequest(BaseModel):
    """API request body for paper search."""

    query: str
    limit: int = Field(default=20, ge=1, le=100)
    sources: list[PaperSource] = Field(
        default_factory=lambda: [
            PaperSource.ARXIV,
            PaperSource.OPENALEX,
            PaperSource.SEMANTIC_SCHOLAR,
        ]
    )


class SearchResponse(BaseModel):
    """API response for paper search."""

    papers: list[Paper]
    total: int
    deduplicated_count: int


class DownloadRequest(BaseModel):
    """API request to download a paper PDF."""

    paper_id: str


class DownloadResponse(BaseModel):
    """API response after download attempt."""

    paper_id: str
    status: str
    path: str | None = None
    message: str = ""