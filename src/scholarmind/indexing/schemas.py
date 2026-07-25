"""Schemas for chunks and index records."""

from __future__ import annotations

from pydantic import BaseModel, Field

from scholarmind.utils.ids import make_uuid


class Chunk(BaseModel):
    """A section-aware retrievable text chunk."""

    chunk_id: str = Field(default_factory=make_uuid)
    paper_id: str
    section_name: str
    section_index: int = 0
    page_number: int = 1
    position: int = 0
    text: str
    token_count: int = 0
    metadata: dict = Field(default_factory=dict)


class IndexStats(BaseModel):
    """Basic statistics about the index."""

    collection: str
    num_vectors: int
    num_papers: int