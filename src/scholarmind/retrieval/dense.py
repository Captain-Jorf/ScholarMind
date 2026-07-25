"""Dense retrieval over the local Qdrant index."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from qdrant_client.http import models as qdrant_models

from scholarmind.indexing.backends.qdrant_store import QdrantStore
from scholarmind.indexing.embedder import BaseEmbedder
from scholarmind.retrieval.errors import RetrievalConfigurationError, RetrievalError
from scholarmind.retrieval.schemas import RetrievalChunk


class DenseRetriever:
    """Dense retriever backed by Qdrant."""

    def __init__(self, store: QdrantStore, embedder: BaseEmbedder) -> None:
        self._store = store
        self._embedder = embedder

    def search(
        self,
        query: str,
        top_k: int = 5,
        paper_ids: Sequence[str] | None = None,
    ) -> list[RetrievalChunk]:
        """Search the vector index and return ranked chunks."""
        normalized_query = query.strip()
        if not normalized_query:
            raise RetrievalError("Query must not be empty.")

        query_vector = self._embed_query(normalized_query)
        query_filter = self._build_filter(paper_ids)
        collection_name = self._get_collection_name()

        try:
            hits = self._store._client.search(
                collection_name=collection_name,
                query_vector=query_vector,
                query_filter=query_filter,
                limit=top_k,
                with_payload=True,
            )
        except Exception as exc:  # pragma: no cover
            raise RetrievalError(f"Qdrant search failed: {exc}") from exc

        chunks = [self._hit_to_chunk(hit) for hit in hits]
        return sorted(chunks, key=lambda item: item.score, reverse=True)

    def _embed_query(self, query: str) -> list[float]:
        """Embed a query using a tolerant adapter over the embedder interface."""
        if hasattr(self._embedder, "embed_query"):
            vector = self._embedder.embed_query(query)
            return self._to_float_list(vector)

        if hasattr(self._embedder, "embed_texts"):
            vector = self._embedder.embed_texts([query])[0]
            return self._to_float_list(vector)

        if hasattr(self._embedder, "embed"):
            vector = self._embedder.embed([query])[0]
            return self._to_float_list(vector)

        if hasattr(self._embedder, "encode"):
            vector = self._embedder.encode([query])[0]
            return self._to_float_list(vector)

        raise RetrievalConfigurationError(
            "Embedder must expose one of: embed_query, embed_texts, embed, or encode."
        )

    def _build_filter(
        self,
        paper_ids: Sequence[str] | None,
    ) -> qdrant_models.Filter | None:
        """Build an optional paper_id filter for Qdrant search."""
        if not paper_ids:
            return None

        return qdrant_models.Filter(
            must=[
                qdrant_models.FieldCondition(
                    key="paper_id",
                    match=qdrant_models.MatchAny(any=list(paper_ids)),
                )
            ]
        )

    def _get_collection_name(self) -> str:
        """Read the collection name from the store in a tolerant way."""
        collection_name = getattr(self._store, "collection_name", None)
        if collection_name:
            return str(collection_name)

        private_collection = getattr(self._store, "_collection", None)
        if private_collection:
            return str(private_collection)

        raise RetrievalConfigurationError("Qdrant store does not expose a collection name.")

    def _hit_to_chunk(self, hit: Any) -> RetrievalChunk:
        """Convert a Qdrant hit into a stable retrieval schema."""
        payload = dict(getattr(hit, "payload", {}) or {})
        page_number = self._coerce_page_number(payload.get("page_number"))

        chunk_id = str(payload.get("chunk_id") or getattr(hit, "id", "unknown-chunk"))
        paper_id = str(payload.get("paper_id") or "unknown-paper")
        paper_title = str(payload.get("paper_title") or payload.get("title") or paper_id)
        section_name = str(payload.get("section_name") or payload.get("section") or "unknown")
        text = str(payload.get("text") or "").strip()

        if not text:
            text = "No text available."

        return RetrievalChunk(
            chunk_id=chunk_id,
            paper_id=paper_id,
            paper_title=paper_title,
            section_name=section_name,
            page_number=page_number,
            text=text,
            score=float(getattr(hit, "score", 0.0)),
        )

    @staticmethod
    def _coerce_page_number(value: Any) -> int | None:
        """Convert supported page number payloads into integers."""
        if isinstance(value, int) and value >= 1:
            return value

        if isinstance(value, str) and value.isdigit():
            page_number = int(value)
            if page_number >= 1:
                return page_number

        return None

    @staticmethod
    def _to_float_list(vector: Any) -> list[float]:
        """Normalize vectors from numpy-like objects to plain Python floats."""
        if hasattr(vector, "tolist"):
            vector = vector.tolist()

        if not isinstance(vector, list):
            vector = list(vector)

        return [float(item) for item in vector]