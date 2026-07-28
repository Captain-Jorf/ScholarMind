"""Sparse retrieval over the local BM25 index."""

from __future__ import annotations

from collections.abc import Sequence

from scholarmind.indexing.backends.bm25_store import BM25Store
from scholarmind.indexing.schemas import Chunk
from scholarmind.retrieval.errors import RetrievalError
from scholarmind.retrieval.schemas import RetrievalChunk


class SparseRetriever:
    """Sparse retriever backed by BM25."""

    def __init__(self, store: BM25Store) -> None:
        self._store = store

    def search(
        self,
        query: str,
        top_k: int = 5,
        paper_ids: Sequence[str] | None = None,
    ) -> list[RetrievalChunk]:
        """Search the BM25 index and return ranked chunks."""
        normalized_query = query.strip()
        if not normalized_query:
            raise RetrievalError("Query must not be empty.")

        hits = self._store.search(
            query=normalized_query,
            top_k=top_k,
            paper_ids=paper_ids,
        )
        chunks = [self._chunk_to_retrieval_chunk(chunk, score) for chunk, score in hits]
        return sorted(chunks, key=lambda item: item.score, reverse=True)

    def _chunk_to_retrieval_chunk(self, chunk: Chunk, score: float) -> RetrievalChunk:
        """Convert an indexed chunk into the retrieval response schema."""
        paper_title = str(
            chunk.metadata.get("paper_title")
            or chunk.metadata.get("title")
            or chunk.paper_id
        )

        text = chunk.text.strip() or "No text available."
        page_number = chunk.page_number if chunk.page_number >= 1 else None

        return RetrievalChunk(
            chunk_id=chunk.chunk_id,
            paper_id=chunk.paper_id,
            paper_title=paper_title,
            section_name=chunk.section_name,
            page_number=page_number,
            text=text,
            score=float(score),
        )