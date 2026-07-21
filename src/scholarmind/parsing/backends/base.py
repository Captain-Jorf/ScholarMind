"""Abstract base class for PDF parser backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

from scholarmind.parsing.schemas import ParsedPage


class BaseParserBackend(ABC):
    """Interface every PDF parsing backend must implement."""

    @property
    @abstractmethod
    def backend_name(self) -> str:
        """Human-readable backend identifier."""

    @abstractmethod
    def extract_pages(self, pdf_path: Path) -> list[ParsedPage]:
        """Extract text page by page.

        Must raise ParserBackendError on failure.
        Should never silently return empty pages; raise instead.
        """