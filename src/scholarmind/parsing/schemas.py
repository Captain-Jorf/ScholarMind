"""Canonical schemas for parsed papers."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

PARSER_VERSION = "0.3.0"


class ParsedPage(BaseModel):
    """Text extracted for a single page."""

    page_number: int
    text: str


class ParsedSection(BaseModel):
    """A logical section of a paper."""

    section_id: str
    section_name: str
    section_index: int
    text: str
    page_start: int
    page_end: int
    confidence: float = 1.0


class ParsedReference(BaseModel):
    """A single bibliographic reference."""

    raw_text: str
    title: str | None = None
    year: int | None = None


class ParsedPaper(BaseModel):
    """Canonical parsed representation of a paper."""

    paper_id: str
    parser_version: str = PARSER_VERSION
    parser_backend: str
    parsed_at: datetime = Field(default_factory=datetime.utcnow)
    num_pages: int
    full_text: str
    pages: list[ParsedPage] = Field(default_factory=list)
    sections: list[ParsedSection] = Field(default_factory=list)
    references: list[ParsedReference] = Field(default_factory=list)
    quality_flags: list[str] = Field(default_factory=list)