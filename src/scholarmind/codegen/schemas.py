"""Schemas for code generation flows."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from scholarmind.retrieval.schemas import Citation, RetrievalMode

CodeGenStyle = Literal["skeleton", "runnable", "pseudocode"]
CodeGenLanguage = Literal["python"]


class CodeGenRequest(BaseModel):
    """Request body for grounded code generation."""

    paper_id: str = Field(..., min_length=1)
    instruction: str | None = Field(default=None, min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    style: CodeGenStyle = "skeleton"
    language: CodeGenLanguage = "python"
    retrieval_mode: RetrievalMode = RetrievalMode.DENSE


class CodeGenResponse(BaseModel):
    """Grounded code generation response returned by the API."""

    paper_id: str
    style: CodeGenStyle = "skeleton"
    language: CodeGenLanguage = "python"
    code: str
    citations: list[Citation]
    weak_context: bool = False