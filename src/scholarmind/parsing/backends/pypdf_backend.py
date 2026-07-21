"""Fallback PDF backend based on pypdf."""

from __future__ import annotations

from pathlib import Path

from loguru import logger
from pypdf import PdfReader

from scholarmind.parsing.backends.base import BaseParserBackend
from scholarmind.parsing.errors import ParserBackendError
from scholarmind.parsing.schemas import ParsedPage


class PypdfBackend(BaseParserBackend):
    """PDF text extraction using pypdf (fallback)."""

    @property
    def backend_name(self) -> str:
        return "pypdf"

    def extract_pages(self, pdf_path: Path) -> list[ParsedPage]:
        try:
            reader = PdfReader(str(pdf_path))
        except Exception as exc:
            logger.warning(f"pypdf failed to open {pdf_path}: {exc}")
            raise ParserBackendError("pypdf", str(exc)) from exc

        pages: list[ParsedPage] = []
        for idx, page in enumerate(reader.pages, start=1):
            try:
                text = page.extract_text() or ""
            except Exception as exc:
                logger.debug(f"pypdf page {idx} extract failed: {exc}")
                text = ""
            pages.append(ParsedPage(page_number=idx, text=text))

        if not any(p.text.strip() for p in pages):
            raise ParserBackendError(
                "pypdf",
                "extracted zero non-empty pages",
            )
        return pages