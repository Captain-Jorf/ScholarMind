"""Simple pickled BM25 sparse store."""

from __future__ import annotations

import pickle
import re
from pathlib import Path

from loguru import logger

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
        self._load()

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

    def upsert(self, chunks: list[Chunk]) -> None:
        for chunk in chunks:
            self._chunks[chunk.chunk_id] = chunk
            self._tokens[chunk.chunk_id] = _tokenize(chunk.text)
        self._flush()

    def delete_paper(self, paper_id: str) -> None:
        to_remove = [
            cid for cid, chunk in self._chunks.items() if chunk.paper_id == paper_id
        ]
        for cid in to_remove:
            self._chunks.pop(cid, None)
            self._tokens.pop(cid, None)
        self._flush()

    def num_chunks(self) -> int:
        return len(self._chunks)

    def num_papers(self) -> int:
        return len({c.paper_id for c in self._chunks.values()})

    def all_chunks(self) -> list[Chunk]:
        return list(self._chunks.values())