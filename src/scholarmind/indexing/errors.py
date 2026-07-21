"""Custom exceptions for the indexing module."""


class IndexingError(Exception):
    """Base exception for indexing operations."""


class EmbeddingError(IndexingError):
    """Raised when embedding generation fails."""


class VectorStoreError(IndexingError):
    """Raised when the vector store rejects an operation."""


class SparseStoreError(IndexingError):
    """Raised when the sparse (BM25) store cannot be read or written."""