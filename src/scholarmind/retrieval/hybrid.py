"""Hybrid retrieval using Reciprocal Rank Fusion (RRF)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from scholarmind.retrieval.schemas import RetrievalChunk


class HybridRetriever:
    """
    Hybrid retriever that fuses dense and sparse results using RRF.

    RRF score:
        score = sum(1 / (k + rank_i))
    """

    def __init__(
        self,
        dense_retriever,
        sparse_retriever,
        rrf_k: int = 60,
    ) -> None:
        self._dense = dense_retriever
        self._sparse = sparse_retriever
        self._rrf_k = rrf_k

    def search(
        self,
        query: str,
        top_k: int = 5,
        paper_ids: Sequence[str] | None = None,
    ) -> list[RetrievalChunk]:
        """Run dense + sparse retrieval and fuse with RRF."""
        dense_hits = self._dense.search(
            query=query,
            top_k=top_k,
            paper_ids=paper_ids,
        )
        sparse_hits = self._sparse.search(
            query=query,
            top_k=top_k,
            paper_ids=paper_ids,
        )

        fused = self._rrf_fuse(dense_hits, sparse_hits)
        return fused[:top_k]

    def _rrf_fuse(
        self,
        dense_hits: list[RetrievalChunk],
        sparse_hits: list[RetrievalChunk],
    ) -> list[RetrievalChunk]:
        """Apply Reciprocal Rank Fusion."""
        scores: dict[str, float] = defaultdict(float)
        chunk_map: dict[str, RetrievalChunk] = {}

        # Dense ranks
        for rank, chunk in enumerate(dense_hits, start=1):
            scores[chunk.chunk_id] += 1.0 / (self._rrf_k + rank)
            chunk_map[chunk.chunk_id] = chunk

        # Sparse ranks
        for rank, chunk in enumerate(sparse_hits, start=1):
            scores[chunk.chunk_id] += 1.0 / (self._rrf_k + rank)
            if chunk.chunk_id not in chunk_map:
                chunk_map[chunk.chunk_id] = chunk

        fused_chunks: list[RetrievalChunk] = []

        for chunk_id, score in scores.items():
            base_chunk = chunk_map[chunk_id]
            fused_chunks.append(
                RetrievalChunk(
                    chunk_id=base_chunk.chunk_id,
                    paper_id=base_chunk.paper_id,
                    paper_title=base_chunk.paper_title,
                    section_name=base_chunk.section_name,
                    page_number=base_chunk.page_number,
                    text=base_chunk.text,
                    score=float(score),
                )
            )

        fused_chunks.sort(key=lambda item: item.score, reverse=True)
        return fused_chunks