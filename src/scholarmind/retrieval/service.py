"""Service layer for retrieval orchestration."""

from __future__ import annotations

from collections.abc import Sequence

from scholarmind.retrieval.dense import DenseRetriever
from scholarmind.retrieval.schemas import RetrievalChunk, RetrievalRequest, RetrievalResult


class RetrievalService:
    """High-level service for dense retrieval."""

    def __init__(self, retriever: DenseRetriever) -> None:
        self._retriever = retriever

    def search(self, request: RetrievalRequest) -> RetrievalResult:
        """Search the index and package the API response."""
        chunks = self.search_chunks(
            query=request.query,
            top_k=request.top_k,
            paper_ids=request.paper_ids,
        )
        return RetrievalResult(
            query=request.query,
            top_k=request.top_k,
            paper_ids=request.paper_ids,
            total_hits=len(chunks),
            chunks=chunks,
        )

    def search_chunks(
        self,
        query: str,
        top_k: int = 5,
        paper_ids: Sequence[str] | None = None,
    ) -> list[RetrievalChunk]:
        """Return only ranked chunks for downstream analysis code."""
        return self._retriever.search(
            query=query,
            top_k=top_k,
            paper_ids=paper_ids,
        )