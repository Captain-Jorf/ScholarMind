"""Simple pickled BM25 sparse store."""

from __future__ import annotations

import pickle
import re
from collections.abc import Sequence
from pathlib import Path

from loguru import logger
from rank_bm25 import BM25Okapi

from scholarmind.config import get_settings
from scholarmind.indexing.errors import SparseStoreError
from scholarmind.indexing.schemas import Chunk

_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


class BM25Store:
    """Disk-persisted BM25 index over chunk text."""

    def __init__(self, path: Path | None = None):
        settings = get_settings()
        self._path = path or (settings.data_dir / "index" / "bm25.pkl")
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._chunks: dict[str, Chunk] = {}
        self._tokens: dict[str, list[str]] = {}
        self._bm25: BM25Okapi | None = None
        self._searchable_chunk_ids: list[str] = []
        self._load()
        self._rebuild_index()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            with self._path.open("rb") as fh:
                data = pickle.load(fh)
            self._chunks = data.get("chunks", {})
            self._tokens = data.get("tokens", {})
            logger.info(f"loaded BM25 index with {len(self._chunks)} chunks")
        except Exception as exc:
            raise SparseStoreError(f"failed to load BM25 index: {exc}") from exc

    def _flush(self) -> None:
        try:
            with self._path.open("wb") as fh:
                pickle.dump({"chunks": self._chunks, "tokens": self._tokens}, fh)
        except Exception as exc:
            raise SparseStoreError(f"failed to save BM25 index: {exc}") from exc

    def _rebuild_index(self) -> None:
        """Rebuild the in-memory BM25 model from stored tokens."""
        self._searchable_chunk_ids = []
        corpus: list[list[str]] = []

        for chunk_id, chunk in self._chunks.items():
            tokens = self._tokens.get(chunk_id)
            if tokens is None:
                tokens = _tokenize(chunk.text)
                self._tokens[chunk_id] = tokens

            if not tokens:
                continue

            self._searchable_chunk_ids.append(chunk_id)
            corpus.append(tokens)

        self._bm25 = BM25Okapi(corpus, epsilon=0.25) if corpus else None

    def upsert(self, chunks: list[Chunk]) -> None:
        for chunk in chunks:
            self._chunks[chunk.chunk_id] = chunk
            self._tokens[chunk.chunk_id] = _tokenize(chunk.text)
        self._rebuild_index()
        self._flush()

    def delete_paper(self, paper_id: str) -> None:
        to_remove = [cid for cid, chunk in self._chunks.items() if chunk.paper_id == paper_id]
        for cid in to_remove:
            self._chunks.pop(cid, None)
            self._tokens.pop(cid, None)
        self._rebuild_index()
        self._flush()

    def search(
            self,
            query: str,
            top_k: int = 5,
            paper_ids: Sequence[str] | None = None,
    ) -> list[tuple[Chunk, float]]:
        """Search the sparse index and return ranked chunks with BM25 scores."""
        normalized_query = query.strip()
        if not normalized_query:
            raise SparseStoreError("query must not be empty")

        if top_k < 1 or self._bm25 is None:
            return []

        query_tokens = _tokenize(normalized_query)
        if not query_tokens:
            return []

        allowed_paper_ids = set(paper_ids) if paper_ids else None
        raw_scores = self._bm25.get_scores(query_tokens)

        # Fallback for very small corpora where BM25 IDF collapses to zero.
        # Use term-frequency overlap so that lexical matches still surface.
        if not any(float(s) > 0.0 for s in raw_scores):
            raw_scores = self._tf_overlap_scores(query_tokens)

        ranked: list[tuple[Chunk, float]] = []
        for idx, raw_score in enumerate(raw_scores):
            score = float(raw_score)
            if score <= 0.0:
                continue

            chunk_id = self._searchable_chunk_ids[idx]
            chunk = self._chunks[chunk_id]

            if allowed_paper_ids and chunk.paper_id not in allowed_paper_ids:
                continue

            ranked.append((chunk, score))

        ranked.sort(key=lambda item: item[1], reverse=True)
        return ranked[:top_k]

    def _tf_overlap_scores(self, query_tokens: list[str]) -> list[float]:
        """Fallback scoring: count query-term occurrences per document."""
        query_set = set(query_tokens)
        scores: list[float] = []
        for chunk_id in self._searchable_chunk_ids:
            doc_tokens = self._tokens[chunk_id]
            hits = sum(1 for t in doc_tokens if t in query_set)
            scores.append(float(hits))
        return scores

    def num_chunks(self) -> int:
        return len(self._chunks)

    def num_papers(self) -> int:
        return len({c.paper_id for c in self._chunks.values()})

    def all_chunks(self) -> list[Chunk]:
        return list(self._chunks.values())