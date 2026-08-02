"""Service layer for retrieval orchestration."""

from __future__ import annotations

from collections.abc import Sequence

from scholarmind.retrieval.dense import DenseRetriever
from scholarmind.retrieval.graph import GraphRetriever
from scholarmind.retrieval.hybrid import HybridRetriever
from scholarmind.retrieval.reranker import RerankerHook
from scholarmind.retrieval.schemas import (
    RetrievalChunk,
    RetrievalMode,
    RetrievalRequest,
    RetrievalResult,
)


class RetrievalService:
    """High-level service supporting dense, hybrid, graph, and hybrid-graph retrieval."""

    def __init__(
        self,
        retriever: DenseRetriever,
        hybrid_retriever: HybridRetriever | None = None,
        reranker: RerankerHook | None = None,
        graph_retriever: GraphRetriever | None = None,
    ) -> None:
        self._retriever = retriever
        self._hybrid = hybrid_retriever
        self._reranker = reranker or RerankerHook()
        self._graph = graph_retriever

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
        if mode == RetrievalMode.GRAPH and self._graph is not None:
            chunks = self._graph.search(
                query=query,
                top_k=top_k,
                paper_ids=paper_ids,
            )
        elif mode == RetrievalMode.HYBRID_GRAPH and self._graph is not None:
            graph_chunks = self._graph.search(
                query=query,
                top_k=top_k,
                paper_ids=paper_ids,
            )
            if self._hybrid is not None:
                hybrid_chunks = self._hybrid.search(
                    query=query,
                    top_k=top_k,
                    paper_ids=paper_ids,
                )
            else:
                hybrid_chunks = self._retriever.search(
                    query=query,
                    top_k=top_k,
                    paper_ids=paper_ids,
                )
            chunks = self._fuse_graph_hybrid(graph_chunks, hybrid_chunks, top_k)
        elif mode == RetrievalMode.HYBRID and self._hybrid is not None:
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

    def _fuse_graph_hybrid(
        self,
        graph_chunks: list[RetrievalChunk],
        hybrid_chunks: list[RetrievalChunk],
        top_k: int,
        rrf_k: int = 60,
    ) -> list[RetrievalChunk]:
        """Fuse graph and hybrid results using RRF."""
        from collections import defaultdict

        scores: dict[str, float] = defaultdict(float)
        chunk_map: dict[str, RetrievalChunk] = {}

        for rank, chunk in enumerate(graph_chunks, start=1):
            scores[chunk.chunk_id] += 1.0 / (rrf_k + rank)
            chunk_map[chunk.chunk_id] = chunk

        for rank, chunk in enumerate(hybrid_chunks, start=1):
            scores[chunk.chunk_id] += 1.0 / (rrf_k + rank)
            if chunk.chunk_id not in chunk_map:
                chunk_map[chunk.chunk_id] = chunk

        fused: list[RetrievalChunk] = []
        for chunk_id, score in scores.items():
            base = chunk_map[chunk_id]
            fused.append(
                RetrievalChunk(
                    chunk_id=base.chunk_id,
                    paper_id=base.paper_id,
                    paper_title=base.paper_title,
                    section_name=base.section_name,
                    page_number=base.page_number,
                    text=base.text,
                    score=score,
                )
            )
        fused.sort(key=lambda c: c.score, reverse=True)
        return fused[:top_k]
