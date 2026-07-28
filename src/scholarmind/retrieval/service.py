"""Service layer for retrieval orchestration."""

from __future__ import annotations

from collections.abc import Sequence

from scholarmind.retrieval.dense import DenseRetriever
from scholarmind.retrieval.hybrid import HybridRetriever
from scholarmind.retrieval.reranker import RerankerHook
from scholarmind.retrieval.schemas import (
    RetrievalChunk,
    RetrievalMode,
    RetrievalRequest,
    RetrievalResult,
)


class RetrievalService:
    """High-level service supporting dense and hybrid retrieval."""

    def __init__(
        self,
        retriever: DenseRetriever,
        hybrid_retriever: HybridRetriever | None = None,
        reranker: RerankerHook | None = None,
    ) -> None:
        self._retriever = retriever
        self._hybrid = hybrid_retriever
        self._reranker = reranker or RerankerHook()

    def search(self, request: RetrievalRequest) -> RetrievalResult:
        """Search the index and package the API response."""
        chunks = self.search_chunks(
            query=request.query,
            top_k=request.top_k,
            paper_ids=request.paper_ids,
            mode=request.mode,
        )
        return RetrievalResult(
            query=request.query,
            top_k=request.top_k,
            paper_ids=request.paper_ids,
            mode=request.mode,
            total_hits=len(chunks),
            chunks=chunks,
        )

    def search_chunks(
        self,
        query: str,
        top_k: int = 5,
        paper_ids: Sequence[str] | None = None,
        mode: RetrievalMode = RetrievalMode.DENSE,
    ) -> list[RetrievalChunk]:
        """Return ranked chunks for downstream analysis code."""
        if mode == RetrievalMode.HYBRID and self._hybrid is not None:
            chunks = self._hybrid.search(
                query=query,
                top_k=top_k,
                paper_ids=paper_ids,
            )
        else:
            chunks = self._retriever.search(
                query=query,
                top_k=top_k,
                paper_ids=paper_ids,
            )

        chunks = self._reranker.rerank(query=query, chunks=chunks)
        return chunks