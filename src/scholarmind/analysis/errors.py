"""Custom errors for analysis module."""

from __future__ import annotations


class AnalysisError(Exception):
    """Base analysis error."""


class LLMProviderError(AnalysisError):
    """Raised when LLM provider fails to generate a response."""


class WeakContextError(AnalysisError):
    """Raised when retrieved context is below the confidence threshold."""

    def __init__(self, top_score: float, threshold: float) -> None:
        self.top_score = top_score
        self.threshold = threshold
        super().__init__(
            f"Top similarity score {top_score:.3f} is below threshold {threshold:.3f}."
        )