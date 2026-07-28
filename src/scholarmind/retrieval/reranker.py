"""Reranker hook (no-op in v0.5.0)."""

from __future__ import annotations

from scholarmind.retrieval.schemas import RetrievalChunk


class RerankerHook:
    """
    Placeholder reranker.

    In v0.5.0 this is a no-op and simply returns the input ranking.
    Designed to allow future cross-encoder integration without
    changing RetrievalService.
    """

    def rerank(
        self,
        query: str,
        chunks: list[RetrievalChunk],
    ) -> list[RetrievalChunk]:
        return chunks