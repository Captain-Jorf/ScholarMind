"""Embedding generation with a real backend and a deterministic fake for tests."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from collections.abc import Sequence

import numpy as np
from loguru import logger

DEFAULT_MODEL_NAME = "BAAI/bge-small-en-v1.5"
DEFAULT_DIM = 384


class BaseEmbedder(ABC):
    """Interface for text embedding backends."""

    @property
    @abstractmethod
    def dim(self) -> int:
        """Embedding vector dimension."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Backend identifier for logging and metadata."""

    @abstractmethod
    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        """Encode a batch of texts into vectors."""


class FakeEmbedder(BaseEmbedder):
    """Deterministic hash-based embedder used in tests.

    Produces stable vectors without downloading any model.
    """

    def __init__(self, dim: int = DEFAULT_DIM):
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    @property
    def name(self) -> str:
        return f"fake-{self._dim}"

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._hash_vec(t) for t in texts]

    def _hash_vec(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        rng = np.random.default_rng(int.from_bytes(digest[:8], "big"))
        vec = rng.standard_normal(self._dim).astype(np.float32)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec.tolist()


class SentenceTransformerEmbedder(BaseEmbedder):
    """Real embeddings via sentence-transformers. Lazily loads the model."""

    def __init__(self, model_name: str = DEFAULT_MODEL_NAME):
        self._model_name = model_name
        self._model = None
        self._dim: int | None = None

    @property
    def dim(self) -> int:
        if self._dim is None:
            self._load()
        assert self._dim is not None
        return self._dim

    @property
    def name(self) -> str:
        return self._model_name

    def _load(self) -> None:
        from sentence_transformers import SentenceTransformer

        logger.info(f"loading embedding model: {self._model_name}")
        self._model = SentenceTransformer(self._model_name)
        self._dim = self._model.get_sentence_embedding_dimension()

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        if self._model is None:
            self._load()
        assert self._model is not None
        vectors = self._model.encode(
            list(texts),
            normalize_embeddings=True,
            convert_to_numpy=True,
        )
        return vectors.tolist()