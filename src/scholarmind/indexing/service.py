"""High-level indexing service: parse -> chunk -> embed -> store."""

from __future__ import annotations

from loguru import logger

from scholarmind.indexing.backends.bm25_store import BM25Store
from scholarmind.indexing.backends.qdrant_store import QdrantStore
from scholarmind.indexing.chunker import SectionAwareChunker
from scholarmind.indexing.embedder import BaseEmbedder, FakeEmbedder
from scholarmind.indexing.schemas import Chunk, IndexStats
from scholarmind.parsing.schemas import ParsedPaper


class IndexingService:
    """Orchestrate chunking, embedding, and dual-store persistence."""

    def __init__(
        self,
        embedder: BaseEmbedder | None = None,
        chunker: SectionAwareChunker | None = None,
        vector_store: QdrantStore | None = None,
        sparse_store: BM25Store | None = None,
    ):
        self._embedder = embedder or FakeEmbedder()
        self._chunker = chunker or SectionAwareChunker()
        self._vector_store = vector_store or QdrantStore(vector_size=self._embedder.dim)
        self._sparse_store = sparse_store or BM25Store()

    def index_paper(self, paper: ParsedPaper, paper_title: str | None = None) -> list[Chunk]:
        """Chunk, embed, and store an already-parsed paper."""
        chunks = self._chunker.chunk(paper)
        if not chunks:
            logger.warning(f"no chunks produced for paper {paper.paper_id}")
            return []
        if paper_title:
            for ch in chunks:
                ch.metadata["paper_title"] = paper_title
        vectors = self._embedder.encode([c.text for c in chunks])
        self._vector_store.upsert(chunks, vectors)
        self._sparse_store.upsert(chunks)
        logger.info(
            f"indexed paper={paper.paper_id} chunks={len(chunks)} "
            f"embedder={self._embedder.name}"
        )
        return chunks

    def delete_paper(self, paper_id: str) -> None:
        self._vector_store.delete_paper(paper_id)
        self._sparse_store.delete_paper(paper_id)

    def stats(self) -> IndexStats:
        return self._vector_store.stats()

    def close(self) -> None:
        self._vector_store.close()