"""Custom errors for retrieval."""

from __future__ import annotations


class RetrievalError(Exception):
    """Base retrieval error."""


class RetrievalConfigurationError(RetrievalError):
    """Raised when retrieval dependencies are misconfigured."""