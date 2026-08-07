"""Local-file Qdrant vector store for chunks."""

from __future__ import annotations

import uuid
from pathlib import Path

from loguru import logger

from scholarmind.config import get_settings
from scholarmind.indexing.errors import VectorStoreError
from scholarmind.indexing.schemas import Chunk, IndexStats

_NAMESPACE = uuid.UUID("6ba7b810-9dad-11d1-80b4-00c04fd430c8")  # UUID namespace DNS


def _to_qdrant_id(chunk_id: str) -> str:
    """Convert any string chunk_id to a valid UUID v5 for Qdrant."""
    try:
        uuid.UUID(chunk_id)
        return chunk_id
    except ValueError:
        return str(uuid.uuid5(_NAMESPACE, chunk_id))


class QdrantStore:
    """Persist chunk embeddings in a local (file-backed) Qdrant collection."""

    def __init__(
        self,
        vector_size: int,
        collection: str | None = None,
        storage_path: Path | None = None,
    ):
        from qdrant_client import QdrantClient
        from qdrant_client.http import models as rest

        settings = get_settings()
        self._collection = collection or settings.qdrant_collection
        self._storage_path = storage_path or (settings.data_dir / "index" / "qdrant")
        self._storage_path.mkdir(parents=True, exist_ok=True)

        self._rest = rest
        self._client = QdrantClient(path=str(self._storage_path))
        self._vector_size = vector_size
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        collections = {c.name for c in self._client.get_collections().collections}
        if self._collection in collections:
            try:
                info = self._client.get_collection(self._collection)
                existing_size = None
                try:
                    cfg = info.config.params.vectors
                    if hasattr(cfg, "size"):
                        existing_size = cfg.size
                    elif isinstance(cfg, dict):
                        first = next(iter(cfg.values())) if cfg else None
                        if first and hasattr(first, "size"):
                            existing_size = first.size
                except Exception:
                    pass
                if existing_size is not None and existing_size != self._vector_size:
                    logger.warning(
                        f"Qdrant collection {self._collection} size mismatch "
                        f"{existing_size} != {self._vector_size}, recreating"
                    )
                    self._client.delete_collection(collection_name=self._collection)
                else:
                    return
            except Exception as exc:
                logger.debug(f"Could not verify existing collection size: {exc}")
                return
        self._client.create_collection(
            collection_name=self._collection,
            vectors_config=self._rest.VectorParams(
                size=self._vector_size,
                distance=self._rest.Distance.COSINE,
            ),
        )
        logger.info(f"created Qdrant collection: {self._collection} size={self._vector_size}")

    def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        if len(chunks) != len(vectors):
            raise VectorStoreError("chunks and vectors length mismatch")
        if not chunks:
            return
        points = [
            self._rest.PointStruct(
                id=_to_qdrant_id(chunk.chunk_id),
                vector=vector,
                payload={
                    "chunk_id": chunk.chunk_id,
                    "paper_id": chunk.paper_id,
                    "section_name": chunk.section_name,
                    "section_index": chunk.section_index,
                    "page_number": chunk.page_number,
                    "position": chunk.position,
                    "text": chunk.text,
                    "token_count": chunk.token_count,
                    **chunk.metadata,
                },
            )
            for chunk, vector in zip(chunks, vectors, strict=False)
        ]
        self._client.upsert(collection_name=self._collection, points=points)

    def delete_paper(self, paper_id: str) -> None:
        self._client.delete(
            collection_name=self._collection,
            points_selector=self._rest.FilterSelector(
                filter=self._rest.Filter(
                    must=[
                        self._rest.FieldCondition(
                            key="paper_id",
                            match=self._rest.MatchValue(value=paper_id),
                        )
                    ]
                )
            ),
        )

    def stats(self) -> IndexStats:
        info = self._client.get_collection(self._collection)
        num_vectors = int(info.vectors_count or info.points_count or 0)

        seen: set[str] = set()
        offset = None
        while True:
            points, offset = self._client.scroll(
                collection_name=self._collection,
                with_payload=True,
                with_vectors=False,
                limit=256,
                offset=offset,
            )
            if not points:
                break
            for p in points:
                payload = p.payload or {}
                paper_id = payload.get("paper_id")
                if paper_id:
                    seen.add(str(paper_id))
            if offset is None:
                break

        return IndexStats(
            collection=self._collection,
            num_vectors=num_vectors,
            num_papers=len(seen),
        )

    def close(self) -> None:
        try:
            self._client.close()
        except Exception as exc:
            logger.debug(f"Qdrant close ignored: {exc}")